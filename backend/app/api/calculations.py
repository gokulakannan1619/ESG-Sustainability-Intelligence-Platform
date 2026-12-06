from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.calculations.carbon_engine import (
    list_calculations,
    list_emission_factors,
    run_carbon_calculation,
)
from app.exceptions.handlers import AppError
from app.services.auth_service import check_company_access, require_auth

calculations_bp = Blueprint("calculations", __name__, url_prefix="/api/v1")


@calculations_bp.get("/calculations/emission-factors")
@require_auth()
def get_factors():
    return jsonify(list_emission_factors()), 200


@calculations_bp.get("/calculations")
@require_auth()
def get_calculations():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_calculations(company_id)), 200


@calculations_bp.post("/calculations/run")
@require_auth(("Administrator", "Sustainability Manager"))
def post_run_calculation():
    body = request.get_json(silent=True) or {}
    company_id = str(body.get("company_id", "")).strip()
    factor_id = str(body.get("emission_factor_id", "")).strip()
    if not company_id or not factor_id:
        raise AppError("company_id and emission_factor_id are required", status_code=400)
    check_company_access(company_id)
    if isinstance(body.get("activity_data"), bool) or isinstance(body.get("reporting_year"), bool):
        raise AppError("activity_data and reporting_year must be numeric values", status_code=400)

    try:
        activity_data = float(body.get("activity_data", 0))
        reporting_year = int(body.get("reporting_year", 2025))
    except (TypeError, ValueError) as exc:
        raise AppError(
            "activity_data and reporting_year must be valid numbers", status_code=400
        ) from exc

    res = run_carbon_calculation(
        company_id=company_id,
        facility_id=body.get("facility_id"),
        scope=str(body.get("scope", "Scope 1")),
        category=str(body.get("category", "General")),
        activity_data=activity_data,
        activity_unit=str(body.get("activity_unit", "MWh")),
        emission_factor_id=factor_id,
        reporting_year=reporting_year,
    )
    return jsonify(res), 201
