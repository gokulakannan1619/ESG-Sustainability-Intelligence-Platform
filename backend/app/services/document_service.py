from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import Any

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.extraction.extractors import extract_document
from app.extraction.normalizer import extract_metrics_from_chunks
from app.models.documents import Document, DocumentChunk, Evidence, ExtractedMetric
from app.models.identity import Company, Facility
from app.rag.hybrid_rag import HybridRAGEngine, IndexedDocumentChunk

ALLOWED_EXTENSIONS: dict[str, str] = {
    ".pdf": "pdf_digital",
    ".xlsx": "excel",
    ".xls": "excel",
    ".docx": "word",
    ".doc": "word",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".tiff": "image",
}


def serialize_document(doc: Document) -> dict[str, Any]:
    return {
        "id": doc.id,
        "company_id": doc.company_id,
        "facility_id": doc.facility_id,
        "filename": doc.filename,
        "document_type": doc.document_type,
        "file_size_bytes": doc.file_size_bytes,
        "reporting_year": doc.reporting_year,
        "status": doc.status,
        "progress_pct": doc.progress_pct,
        "error_message": doc.error_message,
        "uploaded_at": doc.created_at.isoformat(),
    }


def serialize_metric(
    m: ExtractedMetric, doc_name: str, facility_name: str | None
) -> dict[str, Any]:
    return {
        "id": m.id,
        "document_id": m.document_id,
        "document_name": doc_name,
        "company_id": m.company_id,
        "facility_name": facility_name,
        "category": m.category,
        "metric_name": m.metric_name,
        "original_value": m.original_value,
        "normalized_value": m.normalized_value,
        "original_unit": m.original_unit,
        "normalized_unit": m.normalized_unit,
        "reporting_year": m.reporting_year,
        "page_number": m.page_number,
        "paragraph_ref": m.paragraph_ref,
        "excel_sheet": m.excel_sheet,
        "cell_ref": m.cell_ref,
        "extraction_method": m.extraction_method,
        "confidence": m.confidence,
    }


def _compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _normalize_text_hash(text: str) -> str:
    collapsed = " ".join(text.lower().split())
    return hashlib.sha256(collapsed.encode("utf-8")).hexdigest()


def process_stored_document(doc: Document) -> Document:
    """Run extraction, normalization, evidence deduplication, and RAG indexing on a Document."""
    try:
        doc.status = "processing"
        doc.progress_pct = 20
        doc.error_message = None
        db.session.commit()

        result = extract_document(Path(doc.storage_path), doc.document_type)
        doc.metadata_json = result.metadata
        doc.progress_pct = 55

        # Clear prior chunks/metrics if retrying
        db.session.query(DocumentChunk).filter_by(document_id=doc.id).delete()
        db.session.query(ExtractedMetric).filter_by(document_id=doc.id).delete()
        db.session.query(Evidence).filter_by(document_id=doc.id).delete()
        db.session.flush()

        rag_chunks: list[IndexedDocumentChunk] = []
        for chunk in result.chunks:
            content_hash = _normalize_text_hash(chunk.content)
            db_chunk = DocumentChunk(
                document_id=doc.id,
                chunk_index=chunk.chunk_index,
                content=chunk.content,
                content_hash=content_hash,
                page_number=chunk.page_number,
                paragraph_ref=chunk.paragraph_ref,
                excel_sheet=chunk.excel_sheet,
                cell_ref=chunk.cell_ref,
                metadata_json=chunk.metadata,
            )
            db.session.add(db_chunk)
            db.session.flush()
            db_chunk.chroma_id = db_chunk.id

            # Duplicate evidence detection across company's existing primary evidence
            existing_primary = (
                db.session.query(Evidence)
                .join(DocumentChunk, Evidence.chunk_id == DocumentChunk.id)
                .filter(
                    Evidence.company_id == doc.company_id,
                    Evidence.is_primary.is_(True),
                    DocumentChunk.content_hash == content_hash,
                )
                .first()
            )

            db.session.add(
                Evidence(
                    company_id=doc.company_id,
                    facility_id=doc.facility_id,
                    document_id=doc.id,
                    chunk_id=db_chunk.id,
                    source_type="document",
                    excerpt=chunk.content[:1500],
                    page_number=chunk.page_number,
                    paragraph_ref=chunk.paragraph_ref,
                    excel_sheet=chunk.excel_sheet,
                    cell_ref=chunk.cell_ref,
                    reporting_year=doc.reporting_year,
                    is_primary=existing_primary is None,
                    duplicate_of_id=existing_primary.id if existing_primary else None,
                )
            )

            rag_chunks.append(
                IndexedDocumentChunk(
                    chunk_id=db_chunk.id,
                    content=chunk.content,
                    metadata={
                        "company_id": doc.company_id,
                        "facility_id": doc.facility_id,
                        "document_id": doc.id,
                        "reporting_year": doc.reporting_year,
                        "page_number": chunk.page_number,
                        "excel_sheet": chunk.excel_sheet,
                        "cell_ref": chunk.cell_ref,
                    },
                )
            )

        metrics = extract_metrics_from_chunks(result.chunks)
        for m in metrics:
            db.session.add(
                ExtractedMetric(
                    company_id=doc.company_id,
                    facility_id=doc.facility_id,
                    document_id=doc.id,
                    category=m.category,
                    metric_name=m.metric_name,
                    original_value=m.original_value,
                    normalized_value=m.normalized_value,
                    original_unit=m.original_unit,
                    normalized_unit=m.normalized_unit,
                    reporting_year=doc.reporting_year,
                    page_number=m.page_number,
                    paragraph_ref=m.paragraph_ref,
                    excel_sheet=m.excel_sheet,
                    cell_ref=m.cell_ref,
                    extraction_method=m.extraction_method,
                    confidence=m.confidence,
                )
            )

        chroma_dir = str(current_app.config["CHROMA_PERSIST_DIR"])
        if rag_chunks:
            rag = HybridRAGEngine(chroma_dir)
            rag.index_chunks(rag_chunks)

        doc.status = "processed"
        doc.progress_pct = 100
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        doc.status = "failed"
        doc.error_message = str(exc)
        db.session.commit()
    return doc


def upload_and_process_document(
    file: FileStorage,
    company_id: str,
    reporting_year: int,
    facility_id: str | None = None,
    document_type_override: str | None = None,
) -> dict[str, Any]:
    """Validate, store securely on local filesystem, and extract a sustainability document."""
    company = db.session.get(Company, company_id)
    if not company:
        raise NotFoundError(f"Company {company_id} not found")

    if not file.filename:
        raise AppError("Uploaded file is missing a filename", status_code=400)

    original_name = Path(file.filename).name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(f"Unsupported file type: {ext}", status_code=400)

    raw_bytes = file.read()
    max_bytes = int(current_app.config.get("MAX_CONTENT_LENGTH", 50 * 1024 * 1024))
    if len(raw_bytes) == 0 or len(raw_bytes) > max_bytes:
        raise AppError("File size is empty or exceeds configured limit", status_code=400)

    safe_name = f"{uuid.uuid4().hex}_{secure_filename(original_name)}"
    upload_dir = Path(str(current_app.config["UPLOAD_DIR"]))
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = upload_dir / safe_name
    target_path.write_bytes(raw_bytes)

    doc_type = document_type_override or ALLOWED_EXTENSIONS[ext]
    doc = Document(
        company_id=company_id,
        facility_id=facility_id or None,
        filename=original_name,
        safe_filename=safe_name,
        storage_path=str(target_path),
        mime_type=file.mimetype or "application/octet-stream",
        document_type=doc_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=_compute_sha256_bytes(raw_bytes),
        reporting_year=reporting_year,
        status="uploaded",
        progress_pct=0,
    )
    db.session.add(doc)
    db.session.commit()

    processed = process_stored_document(doc)
    return serialize_document(processed)


def list_documents(
    company_id: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    query = db.session.query(Document)
    if company_id:
        query = query.filter_by(company_id=company_id)
    if status:
        query = query.filter_by(status=status)
    docs = query.order_by(Document.created_at.desc()).all()
    return [serialize_document(d) for d in docs]


def get_document_metrics(document_id: str) -> list[dict[str, Any]]:
    doc = db.session.get(Document, document_id)
    if not doc:
        raise NotFoundError(f"Document {document_id} not found")
    fac_name = None
    if doc.facility_id:
        fac = db.session.get(Facility, doc.facility_id)
        fac_name = fac.name if fac else None
    metrics = db.session.query(ExtractedMetric).filter_by(document_id=document_id).all()
    return [serialize_metric(m, doc.filename, fac_name) for m in metrics]


def list_metrics(
    company_id: str | None = None,
    category: str | None = None,
    year: int | None = None,
) -> list[dict[str, Any]]:
    query = db.session.query(ExtractedMetric)
    if company_id:
        query = query.filter_by(company_id=company_id)
    if category:
        query = query.filter_by(category=category)
    if year is not None:
        query = query.filter_by(reporting_year=year)
    rows = query.order_by(ExtractedMetric.created_at.desc()).all()

    doc_names = {d.id: d.filename for d in db.session.query(Document).all()}
    fac_names = {f.id: f.name for f in db.session.query(Facility).all()}
    return [
        serialize_metric(
            m,
            doc_names.get(m.document_id, "Unknown"),
            fac_names.get(m.facility_id) if m.facility_id else None,
        )
        for m in rows
    ]


def search_evidence_records(
    query_text: str | None = None,
    company_id: str | None = None,
    year: int | None = None,
    source_type: str | None = None,
    facility_id: str | None = None,
) -> list[dict[str, Any]]:
    q = db.session.query(Evidence)
    if company_id:
        q = q.filter_by(company_id=company_id)
    if year is not None:
        q = q.filter_by(reporting_year=year)
    if source_type:
        q = q.filter_by(source_type=source_type)
    if facility_id:
        q = q.filter_by(facility_id=facility_id)

    rows = q.order_by(Evidence.created_at.desc()).limit(100).all()
    doc_names = {d.id: d.filename for d in db.session.query(Document).all()}
    fac_names = {f.id: f.name for f in db.session.query(Facility).all()}

    candidates = [
        {
            "id": ev.id,
            "document_id": ev.document_id or "",
            "document_name": doc_names.get(
                ev.document_id or "", ev.source_url or "External Source"
            ),
            "chunk_id": ev.chunk_id or "",
            "source_type": ev.source_type,
            "excerpt": ev.excerpt,
            "page_number": ev.page_number,
            "paragraph_ref": ev.paragraph_ref,
            "excel_sheet": ev.excel_sheet,
            "cell_ref": ev.cell_ref,
            "source_url": ev.source_url,
            "reporting_year": ev.reporting_year,
            "facility_name": fac_names.get(ev.facility_id) if ev.facility_id else None,
            "is_primary": ev.is_primary,
            "duplicate_of_id": ev.duplicate_of_id,
            "relevance_score": None,
        }
        for ev in rows
    ]

    if query_text and query_text.strip() and candidates:
        chroma_dir = str(current_app.config["CHROMA_PERSIST_DIR"])
        rag = HybridRAGEngine(chroma_dir)
        return rag.search(
            query=query_text,
            candidates=candidates,
            company_id=company_id,
            reporting_year=year,
            facility_id=facility_id,
        )
    return candidates
