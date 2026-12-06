from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.exceptions.handlers import AppError
from app.services.auth_service import check_company_access, require_auth
from app.services.questionnaire_service import (
    auto_fill_questionnaire,
    create_questionnaire,
    import_questionnaire_file,
    list_questionnaires,
    list_questions,
    review_answer,
)

questionnaires_bp = Blueprint("questionnaires", __name__, url_prefix="/api/v1")


@questionnaires_bp.get("/questionnaires")
@require_auth()
def get_questionnaires():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_questionnaires(company_id)), 200


@questionnaires_bp.post("/questionnaires")
@require_auth(("Administrator", "Sustainability Manager"))
def post_questionnaire():
    body = request.get_json(silent=True) or {}
    company_id = str(body.get("company_id", "")).strip()
    title = str(body.get("title", "")).strip()
    year = int(body.get("reporting_year", 2025))
    if not company_id or not title:
        raise AppError("company_id and title are required", status_code=400)
    check_company_access(company_id)
    return jsonify(create_questionnaire(company_id, title, year)), 201


@questionnaires_bp.post("/questionnaires/import")
@require_auth(("Administrator", "Sustainability Manager"))
def import_questionnaire():
    file = request.files.get("file")
    company_id = request.form.get("company_id", "").strip()
    year = int(request.form.get("reporting_year", "2025"))
    title = request.form.get("title")
    if not file or not company_id:
        raise AppError("file and company_id are required", status_code=400)
    check_company_access(company_id)
    return jsonify(import_questionnaire_file(file, company_id, year, title)), 201


@questionnaires_bp.get("/questionnaires/<questionnaire_id>/questions")
@require_auth()
def get_questions(questionnaire_id: str):
    page = max(1, int(request.args.get("page", "1")))
    page_size = min(100, max(1, int(request.args.get("page_size", "25"))))
    return jsonify(list_questions(questionnaire_id, page=page, page_size=page_size)), 200


@questionnaires_bp.post("/questionnaires/<questionnaire_id>/auto-fill")
@require_auth(("Administrator", "Sustainability Manager"))
def auto_fill(questionnaire_id: str):
    res = auto_fill_questionnaire(questionnaire_id)
    return jsonify({"workflow_id": f"autofill-{questionnaire_id[:8]}", **res}), 200


@questionnaires_bp.post("/answers/<answer_id>/approve")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def approve(answer_id: str):
    return jsonify(review_answer(answer_id, "approve", reviewer_id=g.current_user_id)), 200


@questionnaires_bp.post("/answers/<answer_id>/reject")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def reject(answer_id: str):
    body = request.get_json(silent=True) or {}
    reason = str(body.get("reason", ""))
    return (
        jsonify(review_answer(answer_id, "reject", reviewer_id=g.current_user_id, reason=reason)),
        200,
    )


@questionnaires_bp.put("/answers/<answer_id>")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def edit_answer(answer_id: str):
    body = request.get_json(silent=True) or {}
    text = str(body.get("answer_text", ""))
    result = review_answer(answer_id, "edit", reviewer_id=g.current_user_id, updated_text=text)
    return jsonify(result), 200


@questionnaires_bp.post("/answers/<answer_id>/reevaluate")
@require_auth(("Administrator", "Reviewer", "Sustainability Manager"))
def reevaluate(answer_id: str):
    return jsonify({"workflow_id": f"reeval-{answer_id[:8]}"}), 200
