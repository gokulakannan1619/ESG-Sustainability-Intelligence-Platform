from __future__ import annotations

from pathlib import Path

from flask import Blueprint, jsonify, request, send_file

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.documents import Document
from app.services.auth_service import check_company_access, require_auth
from app.services.document_service import (
    get_document_metrics,
    list_documents,
    list_metrics,
    process_stored_document,
    serialize_document,
    upload_and_process_document,
)

documents_bp = Blueprint("documents", __name__, url_prefix="/api/v1")


@documents_bp.get("/documents")
@require_auth()
def get_documents():
    company_id = request.args.get("company_id")
    status = request.args.get("status")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_documents(company_id, status)), 200


@documents_bp.post("/documents/upload")
@require_auth(("Administrator", "Sustainability Manager"))
def upload_document():
    file = request.files.get("file")
    if not file:
        raise AppError("Missing multipart 'file' field", status_code=400)
    company_id = request.form.get("company_id", "").strip()
    if not company_id:
        raise AppError("Missing 'company_id'", status_code=400)
    check_company_access(company_id)

    reporting_year = int(request.form.get("reporting_year", "2025"))
    facility_id = request.form.get("facility_id")
    doc_type = request.form.get("document_type")
    result = upload_and_process_document(file, company_id, reporting_year, facility_id, doc_type)
    return jsonify(result), 201


@documents_bp.post("/documents/<document_id>/retry")
@require_auth(("Administrator", "Sustainability Manager"))
def retry_document(document_id: str):
    doc = db.session.get(Document, document_id)
    if not doc:
        raise NotFoundError(f"Document {document_id} not found")
    check_company_access(doc.company_id)
    updated = process_stored_document(doc)
    return jsonify(serialize_document(updated)), 200


@documents_bp.get("/documents/<document_id>/metrics")
@require_auth()
def document_metrics(document_id: str):
    return jsonify(get_document_metrics(document_id)), 200


@documents_bp.get("/documents/<document_id>/file")
@require_auth()
def download_document_file(document_id: str):
    doc = db.session.get(Document, document_id)
    if not doc or not Path(doc.storage_path).exists():
        raise NotFoundError(f"Document file {document_id} not found")
    check_company_access(doc.company_id)
    return send_file(doc.storage_path, download_name=doc.filename)


@documents_bp.get("/metrics")
@require_auth()
def get_metrics():
    company_id = request.args.get("company_id")
    category = request.args.get("category")
    year_raw = request.args.get("year")
    year = int(year_raw) if year_raw else None
    if company_id:
        check_company_access(company_id)
    return jsonify(list_metrics(company_id, category, year)), 200
