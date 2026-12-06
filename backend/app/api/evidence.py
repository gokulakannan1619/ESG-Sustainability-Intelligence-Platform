from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.services.auth_service import check_company_access, require_auth
from app.services.document_service import search_evidence_records

evidence_bp = Blueprint("evidence", __name__, url_prefix="/api/v1")


@evidence_bp.get("/evidence/search")
@require_auth()
def search_evidence():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    year_raw = request.args.get("year")
    year = int(year_raw) if year_raw else None
    query_text = request.args.get("query")
    source_type = request.args.get("source_type")
    facility_id = request.args.get("facility_id")
    results = search_evidence_records(
        query_text=query_text,
        company_id=company_id,
        year=year,
        source_type=source_type,
        facility_id=facility_id,
    )
    return jsonify(results), 200
