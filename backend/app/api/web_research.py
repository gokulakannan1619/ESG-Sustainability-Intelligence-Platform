from __future__ import annotations

from flask import Blueprint, jsonify, request
from requests import RequestException

from app.exceptions.handlers import AppError
from app.services.auth_service import check_company_access, require_auth
from app.services.web_research_service import scrape_and_store_public_sources

web_research_bp = Blueprint("web_research", __name__, url_prefix="/api/v1")


@web_research_bp.post("/web-research/scrape")
@require_auth(("Administrator", "Sustainability Manager"))
def scrape_public_sources():
    body = request.get_json(silent=True) or {}
    company_id = body.get("company_id")
    if not isinstance(company_id, str) or not company_id.strip():
        raise AppError("company_id is required", status_code=400)
    company_id = company_id.strip()
    check_company_access(company_id)

    raw_year = body.get("reporting_year", 2025)
    if isinstance(raw_year, bool):
        raise AppError("reporting_year must be a positive integer", status_code=400)
    try:
        reporting_year = int(raw_year)
    except (TypeError, ValueError) as exc:
        raise AppError("reporting_year must be a positive integer", status_code=400) from exc
    if reporting_year < 1900 or reporting_year > 2200:
        raise AppError("reporting_year must be between 1900 and 2200", status_code=400)

    urls = body.get("urls")
    if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
        raise AppError("Provide between 1 and 10 public source URLs", status_code=400)
    if any(not isinstance(url, str) or not url.strip() or len(url.strip()) > 512 for url in urls):
        raise AppError(
            "Each source URL must be a non-empty string of at most 512 characters",
            status_code=400,
        )

    raw_max_pages = body.get("max_pages", 1)
    if isinstance(raw_max_pages, bool):
        raise AppError("max_pages must be between 1 and 5", status_code=400)
    try:
        max_pages = int(raw_max_pages)
    except (TypeError, ValueError) as exc:
        raise AppError("max_pages must be between 1 and 5", status_code=400) from exc
    if not 1 <= max_pages <= 5:
        raise AppError("max_pages must be between 1 and 5", status_code=400)

    try:
        result = scrape_and_store_public_sources(
            company_id=company_id,
            reporting_year=reporting_year,
            urls=[url.strip() for url in urls],
            max_pages=max_pages,
        )
    except (ValueError, PermissionError, RequestException) as exc:
        raise AppError(str(exc), status_code=422) from exc
    return jsonify(result), 201
