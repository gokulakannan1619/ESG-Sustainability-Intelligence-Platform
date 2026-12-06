from __future__ import annotations

import math
import re
from typing import Any

from flask import Blueprint, jsonify, request

from app.exceptions.handlers import AppError
from app.extensions import db
from app.models.documents import Evidence, ExtractedMetric
from app.models.esg_governance import Conflict
from app.models.identity import Company
from app.models.quality import QualityEvaluation
from app.models.questionnaires import Answer, Question, Questionnaire
from app.services.auth_service import check_company_access, require_auth

quality_bp = Blueprint("quality", __name__, url_prefix="/api/v1")


def _normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _score(correct: int, total: int) -> float | None:
    return round(correct * 100.0 / total, 2) if total else None


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _validate_year(value: Any) -> int:
    if isinstance(value, bool):
        raise AppError("reporting_year must be an integer between 1900 and 2200", 400)
    try:
        year = int(value)
    except (TypeError, ValueError) as exc:
        raise AppError("reporting_year must be an integer between 1900 and 2200", 400) from exc
    if not 1900 <= year <= 2200:
        raise AppError("reporting_year must be an integer between 1900 and 2200", 400)
    return year


@quality_bp.post("/evaluations/ground-truth")
@require_auth(("Administrator", "Sustainability Manager"))
def evaluate_ground_truth():
    body = request.get_json(silent=True) or {}
    company_id = body.get("company_id")
    if not isinstance(company_id, str) or not company_id.strip():
        raise AppError("company_id is required", 400)
    company_id = company_id.strip()
    check_company_access(company_id)
    if not db.session.get(Company, company_id):
        raise AppError("Company not found", 404)

    reporting_year = _validate_year(body.get("reporting_year", 2025))
    expected_metrics = body.get("expected_metrics")
    expected_answers = body.get("expected_answers", [])
    if not isinstance(expected_metrics, list) or not 1 <= len(expected_metrics) <= 1000:
        raise AppError("expected_metrics must contain 1 to 1000 labeled metrics", 400)
    if not isinstance(expected_answers, list) or len(expected_answers) > 1000:
        raise AppError("expected_answers must contain no more than 1000 labeled answers", 400)

    tolerance = body.get("numeric_tolerance", 0.0001)
    if not _is_finite_number(tolerance):
        raise AppError("numeric_tolerance must be a non-negative number", 400)
    if not 0 <= float(tolerance) <= 1:
        raise AppError("numeric_tolerance must be between 0 and 1", 400)

    metric_results: list[dict[str, Any]] = []
    correct_metrics = 0
    validated_metrics = 0
    metrics_with_evidence = 0
    for expected in expected_metrics:
        if not isinstance(expected, dict):
            raise AppError("Each expected metric must be an object", 400)
        name = expected.get("metric_name")
        value = expected.get("normalized_value")
        unit = expected.get("normalized_unit")
        if not isinstance(name, str) or not name.strip() or len(name) > 200:
            raise AppError("Each metric requires a metric_name of at most 200 characters", 400)
        if not _is_finite_number(value):
            raise AppError(f"Metric '{name}' requires a finite normalized_value", 400)
        if not isinstance(unit, str) or not unit.strip() or len(unit) > 64:
            raise AppError(f"Metric '{name}' requires a normalized_unit", 400)

        candidates = (
            db.session.query(ExtractedMetric)
            .filter_by(
                company_id=company_id,
                reporting_year=reporting_year,
                metric_name=name.strip(),
            )
            .order_by(ExtractedMetric.created_at.desc())
            .all()
        )
        matched = next(
            (
                metric
                for metric in candidates
                if metric.normalized_unit.strip().casefold() == unit.strip().casefold()
                and abs(metric.normalized_value - float(value)) <= float(tolerance)
            ),
            None,
        )
        if matched:
            correct_metrics += 1
            linked_evidence = (
                db.session.query(Evidence.id)
                .filter_by(
                    company_id=company_id,
                    reporting_year=reporting_year,
                    document_id=matched.document_id,
                )
                .first()
            )
            has_evidence = linked_evidence is not None
            if has_evidence:
                metrics_with_evidence += 1
            has_open_conflict = (
                db.session.query(Conflict.id)
                .filter_by(
                    company_id=company_id,
                    reporting_year=reporting_year,
                    metric_name=name.strip(),
                )
                .filter(Conflict.status != "Resolved")
                .first()
                is not None
            )
            if has_evidence and not has_open_conflict:
                validated_metrics += 1
        else:
            has_evidence = False
            has_open_conflict = False

        metric_results.append(
            {
                "metric_name": name.strip(),
                "matched": matched is not None,
                "evidence_linked": has_evidence,
                "open_conflict": has_open_conflict,
            }
        )

    answer_results: list[dict[str, Any]] = []
    correct_answers = 0
    evidence_covered_answers = 0
    for expected in expected_answers:
        if not isinstance(expected, dict):
            raise AppError("Each expected answer must be an object", 400)
        question_id = expected.get("question_id")
        expected_answer = expected.get("answer")
        if not isinstance(question_id, str) or not question_id.strip():
            raise AppError("Each expected answer requires a question_id", 400)
        if not isinstance(expected_answer, str) or not expected_answer.strip():
            raise AppError("Each expected answer requires a non-empty answer", 400)

        row = (
            db.session.query(Answer, Questionnaire.company_id, Questionnaire.reporting_year)
            .join(Question, Answer.question_id == Question.id)
            .join(Questionnaire, Question.questionnaire_id == Questionnaire.id)
            .filter(
                Answer.question_id == question_id,
                Questionnaire.company_id == company_id,
                Questionnaire.reporting_year == reporting_year,
            )
            .first()
        )
        answer = row[0] if row else None
        matched_answer = bool(
            answer and _normalized_text(answer.answer_text) == _normalized_text(expected_answer)
        )
        if matched_answer:
            correct_answers += 1
        evidence_ids = answer.evidence_ids_json if answer else []
        valid_evidence_count = (
            db.session.query(Evidence.id)
            .filter(
                Evidence.id.in_(evidence_ids),
                Evidence.company_id == company_id,
                Evidence.reporting_year == reporting_year,
            )
            .count()
            if evidence_ids
            else 0
        )
        has_evidence = valid_evidence_count > 0
        if has_evidence:
            evidence_covered_answers += 1
        answer_results.append(
            {
                "question_id": question_id,
                "matched": matched_answer,
                "evidence_linked": has_evidence,
            }
        )

    evidence_coverage = (
        _score(evidence_covered_answers, len(expected_answers))
        if expected_answers
        else _score(metrics_with_evidence, len(expected_metrics))
    )
    evaluation = QualityEvaluation(
        company_id=company_id,
        reporting_year=reporting_year,
        extraction_accuracy_pct=_score(correct_metrics, len(expected_metrics)),
        autofill_accuracy_pct=_score(correct_answers, len(expected_answers)),
        evidence_coverage_pct=evidence_coverage,
        validation_pass_rate_pct=_score(validated_metrics, len(expected_metrics)),
        expected_metrics=len(expected_metrics),
        expected_answers=len(expected_answers),
        details_json={"metrics": metric_results, "answers": answer_results},
    )
    db.session.add(evaluation)
    db.session.commit()

    return (
        jsonify(
            {
                "id": evaluation.id,
                "company_id": company_id,
                "reporting_year": reporting_year,
                "extraction_accuracy_pct": evaluation.extraction_accuracy_pct,
                "autofill_accuracy_pct": evaluation.autofill_accuracy_pct,
                "evidence_coverage_pct": evaluation.evidence_coverage_pct,
                "validation_pass_rate_pct": evaluation.validation_pass_rate_pct,
                "expected_metrics": evaluation.expected_metrics,
                "expected_answers": evaluation.expected_answers,
                "details": evaluation.details_json,
                "evaluated_at": evaluation.created_at.isoformat(),
            }
        ),
        201,
    )
