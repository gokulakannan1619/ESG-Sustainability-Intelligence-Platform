from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.compliance.compliance_engine import evaluate_company_compliance
from app.exceptions.handlers import AppError
from app.extensions import db
from app.models.esg_governance import AuditLog, ComplianceResult
from app.models.identity import User
from app.services.auth_service import check_company_access, require_auth
from app.services.conflict_service import list_conflicts, resolve_conflict

compliance_conflicts_bp = Blueprint("compliance_conflicts", __name__, url_prefix="/api/v1")


@compliance_conflicts_bp.get("/compliance")
@require_auth()
def get_compliance():
    company_id = request.args.get("company_id", "").strip()
    if not company_id:
        raise AppError("company_id is required", status_code=400)
    check_company_access(company_id)
    framework = request.args.get("framework")
    year = int(request.args.get("year", "2025"))
    return jsonify(evaluate_company_compliance(company_id, year, framework)), 200


@compliance_conflicts_bp.put("/compliance/<result_id>/assessment")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def put_compliance_assessment(result_id: str):
    body = request.get_json(silent=True) or {}
    applicable = body.get("applicable")
    material = body.get("material")
    rationale = str(body.get("rationale", "")).strip()
    if not isinstance(applicable, bool) or not isinstance(material, bool):
        raise AppError("applicable and material must be boolean values", status_code=400)
    if not rationale:
        raise AppError("Assessment rationale is mandatory", status_code=400)

    result = db.session.get(ComplianceResult, result_id)
    if not result:
        raise AppError("Compliance assessment not found", status_code=404)
    check_company_access(result.company_id)
    result.applicable = applicable
    result.material = material
    reviewer = db.session.get(User, g.current_user_id)
    db.session.add(
        AuditLog(
            company_id=result.company_id,
            agent_task="ComplianceAssessment",
            verification_status="Human Assessed",
            approval_status="Assessment Recorded",
            reviewer_name=reviewer.full_name if reviewer else None,
            final_answer_summary=(
                f"Applicable: {applicable}; Material: {material}. Rationale: {rationale}"
            ),
        )
    )
    db.session.commit()
    results = evaluate_company_compliance(result.company_id, result.reporting_year)
    return jsonify(next(item for item in results if item["id"] == result_id)), 200


@compliance_conflicts_bp.get("/conflicts")
@require_auth()
def get_conflicts():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_conflicts(company_id)), 200


@compliance_conflicts_bp.post("/conflicts/<conflict_id>/resolve")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def post_resolve_conflict(conflict_id: str):
    body = request.get_json(silent=True) or {}
    action = str(body.get("action", "Investigate"))
    explanation = str(body.get("explanation", ""))
    return jsonify(resolve_conflict(conflict_id, action, explanation)), 200
