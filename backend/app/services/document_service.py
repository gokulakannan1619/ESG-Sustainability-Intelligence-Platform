from __future__ import annotations

import hashlib
import io
import logging
import tempfile
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Any

from flask import Flask, current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.extraction.extractors import extract_document
from app.extraction.normalizer import extract_metrics_from_chunks
from app.models.documents import Document, DocumentChunk, Evidence, ExtractedMetric
from app.models.identity import Company, Facility
from app.rag.hybrid_rag import HybridRAGEngine, IndexedDocumentChunk
from app.services.conflict_service import detect_metric_conflicts
from app.services.file_encryption import encrypt_document, read_document

logger = logging.getLogger(__name__)
_DOCUMENT_PROCESSOR = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="document-processing",
)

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

_FILE_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".doc": "application/msword",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tiff": "image/tiff",
}


def _validate_upload_content(extension: str, data: bytes) -> str:
    """Confirm file content matches its extension before persisting it."""
    valid = False
    if extension == ".pdf":
        valid = data.startswith(b"%PDF-")
    elif extension in {".xls", ".doc"}:
        valid = data.startswith(bytes.fromhex("D0CF11E0A1B11AE1"))
    elif extension in {".xlsx", ".docx"}:
        expected_member = "xl/workbook.xml" if extension == ".xlsx" else "word/document.xml"
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                entries = archive.infolist()
                expanded_size = sum(entry.file_size for entry in entries)
                valid = (
                    expected_member in archive.namelist()
                    and expanded_size <= 250 * 1024 * 1024
                    and all(
                        entry.file_size <= max(entry.compress_size, 1) * 100 for entry in entries
                    )
                )
        except zipfile.BadZipFile:
            valid = False
    elif extension in {".png", ".jpg", ".jpeg", ".tiff"}:
        try:
            with Image.open(io.BytesIO(data)) as image:
                expected_format = {
                    ".png": "PNG",
                    ".jpg": "JPEG",
                    ".jpeg": "JPEG",
                    ".tiff": "TIFF",
                }[extension]
                valid = image.format == expected_format and image.width * image.height <= 40_000_000
                image.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            valid = False

    if not valid:
        raise AppError(
            "File content does not match the permitted file type",
            status_code=400,
            error_code="invalid_file_content",
        )
    return _FILE_MIME_TYPES[extension]


@lru_cache(maxsize=4)
def _get_rag_engine(persist_dir: str) -> HybridRAGEngine:
    return HybridRAGEngine(persist_dir)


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
    document_id = doc.id
    try:
        doc.status = "processing"
        doc.progress_pct = 20
        doc.error_message = None
        db.session.commit()

        source_path = Path(doc.storage_path)
        temporary_path: Path | None = None
        if current_app.config.get("DOCUMENT_ENCRYPTION_KEY"):
            with tempfile.NamedTemporaryFile(
                suffix=source_path.suffix,
                dir=str(current_app.config["PROCESSED_DIR"]),
                delete=False,
            ) as temporary_file:
                temporary_file.write(read_document(source_path))
                temporary_path = Path(temporary_file.name)
        try:
            result = extract_document(temporary_path or source_path, doc.document_type)
        finally:
            if temporary_path:
                temporary_path.unlink(missing_ok=True)
        doc.metadata_json = result.metadata
        doc.progress_pct = 55
        db.session.commit()

        # Clear prior chunks/metrics if retrying
        db.session.query(DocumentChunk).filter_by(document_id=doc.id).delete()
        db.session.query(ExtractedMetric).filter_by(document_id=doc.id).delete()
        db.session.query(Evidence).filter_by(document_id=doc.id).delete()
        db.session.flush()

        rag_chunks: list[IndexedDocumentChunk] = []
        content_hashes = {_normalize_text_hash(chunk.content) for chunk in result.chunks}
        primary_evidence_by_hash: dict[str, str] = {}
        if content_hashes:
            existing_primary = (
                db.session.query(DocumentChunk.content_hash, Evidence.id)
                .join(Evidence, Evidence.chunk_id == DocumentChunk.id)
                .filter(
                    Evidence.company_id == doc.company_id,
                    Evidence.is_primary.is_(True),
                    DocumentChunk.content_hash.in_(content_hashes),
                )
                .all()
            )
            primary_evidence_by_hash = {
                content_hash: evidence_id for content_hash, evidence_id in existing_primary
            }

        chunks_to_add: list[DocumentChunk] = []
        evidence_to_add: list[Evidence] = []
        for chunk in result.chunks:
            content_hash = _normalize_text_hash(chunk.content)
            db_chunk = DocumentChunk(
                id=str(uuid.uuid4()),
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
            db_chunk.chroma_id = db_chunk.id

            existing_primary_id = primary_evidence_by_hash.get(content_hash)
            evidence_id = str(uuid.uuid4())
            evidence_to_add.append(
                Evidence(
                    id=evidence_id,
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
                    is_primary=existing_primary_id is None,
                    duplicate_of_id=existing_primary_id,
                )
            )
            if existing_primary_id is None:
                primary_evidence_by_hash[content_hash] = evidence_id
            chunks_to_add.append(db_chunk)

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

        db.session.add_all(chunks_to_add)
        db.session.add_all(evidence_to_add)
        db.session.flush()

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
            rag = _get_rag_engine(chroma_dir)
            rag.index_chunks(rag_chunks)

        doc.status = "processed"
        doc.progress_pct = 100
        db.session.commit()
        try:
            detect_metric_conflicts(doc.company_id, doc.reporting_year)
        except Exception:
            logger.warning(
                "Conflict detection failed after processing document %s",
                document_id,
                exc_info=True,
            )
    except Exception as exc:
        logger.exception("Document processing failed for document %s", document_id)
        db.session.rollback()
        failed_doc = db.session.get(Document, document_id)
        if failed_doc:
            failed_doc.status = "failed"
            failed_doc.error_message = str(exc)
            db.session.commit()
    processed_doc = db.session.get(Document, document_id)
    if not processed_doc:
        raise NotFoundError(f"Document {document_id} not found")
    return processed_doc


def store_document_upload(
    file: FileStorage,
    company_id: str,
    reporting_year: int,
    facility_id: str | None = None,
    document_type_override: str | None = None,
) -> Document:
    """Validate and store a sustainability document before extraction."""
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
    detected_mime_type = _validate_upload_content(ext, raw_bytes)

    safe_name = f"{uuid.uuid4().hex}_{secure_filename(original_name)}"
    upload_dir = Path(str(current_app.config["UPLOAD_DIR"]))
    upload_dir.mkdir(parents=True, exist_ok=True)
    target_path = upload_dir / safe_name
    target_path.write_bytes(encrypt_document(raw_bytes))

    doc_type = document_type_override or ALLOWED_EXTENSIONS[ext]
    doc = Document(
        company_id=company_id,
        facility_id=facility_id or None,
        filename=original_name,
        safe_filename=safe_name,
        storage_path=str(target_path),
        mime_type=detected_mime_type,
        document_type=doc_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=_compute_sha256_bytes(raw_bytes),
        reporting_year=reporting_year,
        status="uploaded",
        progress_pct=0,
    )
    db.session.add(doc)
    db.session.commit()
    return doc


def upload_and_process_document(
    file: FileStorage,
    company_id: str,
    reporting_year: int,
    facility_id: str | None = None,
    document_type_override: str | None = None,
) -> dict[str, Any]:
    """Synchronous upload processing for tests and explicitly synchronous callers."""
    doc = store_document_upload(
        file, company_id, reporting_year, facility_id, document_type_override
    )
    return serialize_document(process_stored_document(doc))


def queue_document_processing(document_id: str, flask_app: Flask) -> None:
    """Persist processing state and run document extraction outside the request."""
    doc = db.session.get(Document, document_id)
    if not doc:
        raise NotFoundError(f"Document {document_id} not found")
    doc.status = "processing"
    doc.progress_pct = 5
    doc.error_message = None
    db.session.commit()

    def process_in_background() -> None:
        with flask_app.app_context():
            try:
                background_doc = db.session.get(Document, document_id)
                if not background_doc:
                    logger.error("Queued document %s disappeared before processing", document_id)
                    return
                process_stored_document(background_doc)
            finally:
                db.session.remove()

    try:
        _DOCUMENT_PROCESSOR.submit(process_in_background)
    except RuntimeError as exc:
        doc.status = "failed"
        doc.error_message = str(exc)
        db.session.commit()
        raise


def list_documents(
    company_id: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    query = db.session.query(Document)
    if company_id:
        query = query.filter_by(company_id=company_id)
    if status:
        query = query.filter_by(status=status)
    docs = query.order_by(Document.created_at.desc()).all()
    changed = False
    for d in docs:
        if d.status == "processing" and d.storage_path and not Path(d.storage_path).exists():
            d.status = "failed"
            d.progress_pct = 0
            d.error_message = "File missing after server restart — please re-upload"
            changed = True
    if changed:
        db.session.commit()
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
    query = (
        db.session.query(ExtractedMetric, Document.filename, Facility.name)
        .outerjoin(Document, ExtractedMetric.document_id == Document.id)
        .outerjoin(Facility, ExtractedMetric.facility_id == Facility.id)
    )
    if company_id:
        query = query.filter(ExtractedMetric.company_id == company_id)
    if category:
        query = query.filter(ExtractedMetric.category == category)
    if year is not None:
        query = query.filter(ExtractedMetric.reporting_year == year)
    rows = query.order_by(ExtractedMetric.created_at.desc()).all()
    return [
        serialize_metric(metric, filename or "Unknown", facility_name)
        for metric, filename, facility_name in rows
    ]


def search_evidence_records(
    query_text: str | None = None,
    company_id: str | None = None,
    year: int | None = None,
    source_type: str | None = None,
    facility_id: str | None = None,
) -> list[dict[str, Any]]:
    q = (
        db.session.query(Evidence, Document.filename, Facility.name, Company.name)
        .outerjoin(Document, Evidence.document_id == Document.id)
        .outerjoin(Facility, Evidence.facility_id == Facility.id)
        .outerjoin(Company, Evidence.company_id == Company.id)
    )
    if company_id:
        q = q.filter(Evidence.company_id == company_id)
    if year is not None:
        q = q.filter(Evidence.reporting_year == year)
    if source_type:
        q = q.filter(Evidence.source_type == source_type)
    if facility_id:
        q = q.filter(Evidence.facility_id == facility_id)

    rows = q.order_by(Evidence.created_at.desc()).limit(100).all()

    candidates = [
        {
            "id": ev.id,
            "company_id": ev.company_id,
            "company_name": company_name or "Company",
            "document_id": ev.document_id or "",
            "document_name": filename or ev.source_url or "External Source",
            "chunk_id": ev.chunk_id or "",
            "source_type": ev.source_type,
            "excerpt": ev.excerpt,
            "page_number": ev.page_number,
            "paragraph_ref": ev.paragraph_ref,
            "excel_sheet": ev.excel_sheet,
            "cell_ref": ev.cell_ref,
            "source_url": ev.source_url,
            "reporting_year": ev.reporting_year,
            "facility_name": facility_name,
            "is_primary": ev.is_primary,
            "duplicate_of_id": ev.duplicate_of_id,
            "relevance_score": None,
        }
        for ev, filename, facility_name, company_name in rows
    ]

    if query_text and query_text.strip() and candidates:
        chroma_dir = str(current_app.config["CHROMA_PERSIST_DIR"])
        rag = _get_rag_engine(chroma_dir)
        return rag.search(
            query=query_text,
            candidates=candidates,
            company_id=company_id,
            reporting_year=year,
            facility_id=facility_id,
        )
    return candidates
