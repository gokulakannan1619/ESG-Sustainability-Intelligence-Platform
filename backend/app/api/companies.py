from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.schemas.companies import CompanyCreateRequest, CompanyUpdateRequest, FacilityCreateRequest
from app.services.auth_service import check_company_access, require_auth
from app.services.company_service import (
    create_company,
    create_facility,
    list_companies,
    list_facilities,
    update_company,
)

companies_bp = Blueprint("companies", __name__, url_prefix="/api/v1")


@companies_bp.get("/companies")
@require_auth()
def get_companies():
    return jsonify(list_companies()), 200


@companies_bp.post("/companies")
@require_auth(("Administrator", "Sustainability Manager"))
def post_company():
    payload = CompanyCreateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify(create_company(payload)), 201


@companies_bp.put("/companies/<company_id>")
@require_auth(("Administrator", "Sustainability Manager"))
def put_company(company_id: str):
    check_company_access(company_id)
    payload = CompanyUpdateRequest.model_validate(request.get_json(silent=True) or {})
    return jsonify(update_company(company_id, payload)), 200


@companies_bp.get("/facilities")
@require_auth()
def get_facilities():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_facilities(company_id)), 200


@companies_bp.post("/facilities")
@require_auth(("Administrator", "Sustainability Manager"))
def post_facility():
    payload = FacilityCreateRequest.model_validate(request.get_json(silent=True) or {})
    check_company_access(payload.company_id)
    return jsonify(create_facility(payload)), 201
