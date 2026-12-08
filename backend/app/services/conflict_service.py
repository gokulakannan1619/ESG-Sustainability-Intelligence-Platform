from __future__ import annotations

from datetime import UTC, datetime
from itertools import combinations
from typing import Any

from sqlalchemy import func

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.documents import Document, Evidence, ExtractedMetric
from app.models.esg_governance import Conflict
from app.models.identity import Facility


def detect_metric_conflicts(company_id: str, reporting_year: int) -> list[Conflict]:
    """Detect conflicting normalized metric values for the same company, year, and facility."""
    metrics = (
        db.session.query(ExtractedMetric)
        .filter_by(company_id=company_id, reporting_year=reporting_year)
        .all()
    )

    grouped: dict[tuple[str, str | None], list[ExtractedMetric]] = {}
    for m in metrics:
        key = (m.metric_name.lower(), m.facility_id)
        grouped.setdefault(key, []).append(m)

    created_or_existing: list[Conflict] = []
    for (_metric_key, _fac_id), group in grouped.items():
        if len(group) < 2:
            continue
        for first, other in combinations(group, 2):
            if first.document_id == other.document_id:
                continue
            unit_mismatch = first.normalized_unit.casefold() != other.normalized_unit.casefold()
            value_difference = abs(first.normalized_value - other.normalized_value)
            quality_mismatch = first.data_quality.casefold() != other.data_quality.casefold()
            if not (unit_mismatch or value_difference > 1e-4 or quality_mismatch):
                continue

            differences = []
            if unit_mismatch:
                differences.append(
                    f"Normalized unit mismatch: {first.normalized_unit} vs "
                    f"{other.normalized_unit}"
                )
            if value_difference > 1e-4:
                differences.append(f"Delta of {value_difference:.4f} {first.normalized_unit}")
            if quality_mismatch:
                differences.append(
                    f"Data quality differs: {first.data_quality} vs {other.data_quality}"
                )

            existing = (
                db.session.query(Conflict)
                .filter_by(
                    company_id=company_id,
                    metric_name=first.metric_name,
                    reporting_year=reporting_year,
                )
                .first()
            )
            if existing:
                if existing.status == "Open":
                    existing.difference_summary = "; ".join(differences)[:255]
                created_or_existing.append(existing)
                break

            ev_left = _evidence_for_metric(first)
            ev_right = _evidence_for_metric(other)

            conflict = Conflict(
                company_id=company_id,
                metric_name=first.metric_name,
                reporting_year=reporting_year,
                left_evidence_id=ev_left.id if ev_left else None,
                right_evidence_id=ev_right.id if ev_right else None,
                difference_summary="; ".join(differences)[:255],
                reason="Metric values, normalized units, or actual/estimated classifications "
                "differ across independent source documents.",
                status="Open",
            )
            db.session.add(conflict)
            db.session.flush()
            created_or_existing.append(conflict)
            break

    db.session.commit()
    return created_or_existing


def _evidence_for_metric(metric: ExtractedMetric) -> Evidence | None:
    query = db.session.query(Evidence).filter_by(document_id=metric.document_id)
    if metric.page_number is not None:
        query = query.filter_by(page_number=metric.page_number)
    elif metric.paragraph_ref:
        query = query.filter_by(paragraph_ref=metric.paragraph_ref)
    elif metric.cell_ref:
        query = query.filter_by(cell_ref=metric.cell_ref)
    return query.order_by(Evidence.is_primary.desc()).first()


def _serialize_conflict_side(evidence_id: str | None, metric_name: str) -> dict[str, Any]:
    if not evidence_id:
        return {
            "evidence_id": "",
            "value": "N/A",
            "unit": "",
            "reporting_year": 0,
            "facility_name": "Corporate",
            "boundary": "Operational Control",
            "data_quality": "Actual",
            "source_name": "Unavailable",
            "reference": "",
        }
    ev = db.session.get(Evidence, evidence_id)
    if not ev:
        return {
            "evidence_id": evidence_id,
            "value": "N/A",
            "unit": "",
            "reporting_year": 0,
            "facility_name": "Corporate",
            "boundary": "Operational Control",
            "data_quality": "Actual",
            "source_name": "Unavailable",
            "reference": "",
        }
    doc = db.session.get(Document, ev.document_id) if ev.document_id else None
    fac = db.session.get(Facility, ev.facility_id) if ev.facility_id else None
    metric = (
        db.session.query(ExtractedMetric)
        .filter(
            ExtractedMetric.document_id == ev.document_id,
            func.lower(ExtractedMetric.metric_name) == metric_name.casefold(),
        )
        .first()
        if ev.document_id
        else None
    )
    return {
        "evidence_id": ev.id,
        "value": metric.original_value if metric else ev.excerpt[:40],
        "unit": metric.original_unit if metric else "",
        "reporting_year": ev.reporting_year,
        "facility_name": fac.name if fac else "Corporate",
        "boundary": fac.reporting_boundary if fac else "Operational Control",
        "data_quality": metric.data_quality if metric else "Actual",
        "source_name": doc.filename if doc else (ev.source_url or "Source"),
        "reference": (
            f"Page {ev.page_number}"
            if ev.page_number
            else f"{ev.excel_sheet or ''} {ev.cell_ref or ''}".strip()
        ),
    }


def list_conflicts(company_id: str | None = None) -> list[dict[str, Any]]:
    q = db.session.query(Conflict)
    if company_id:
        q = q.filter_by(company_id=company_id)
    rows = q.order_by(Conflict.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "company_id": c.company_id,
            "metric_name": c.metric_name,
            "status": c.status,
            "difference_summary": c.difference_summary,
            "reason": c.reason,
            "left_source": _serialize_conflict_side(c.left_evidence_id, c.metric_name),
            "right_source": _serialize_conflict_side(c.right_evidence_id, c.metric_name),
            "reviewer_decision": c.reviewer_decision,
            "resolution_explanation": c.resolution_explanation,
            "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None,
        }
        for c in rows
    ]


def resolve_conflict(conflict_id: str, action: str, explanation: str) -> dict[str, Any]:
    conflict = db.session.get(Conflict, conflict_id)
    if not conflict:
        raise NotFoundError(f"Conflict {conflict_id} not found")
    if not explanation.strip():
        raise AppError("Resolution explanation is mandatory", status_code=400)

    status_map = {
        "Investigate": "Investigating",
        "Request Evidence": "Investigating",
        "Escalate": "Escalated",
        "Resolve": "Resolved",
    }
    if action not in status_map:
        raise AppError(f"Unknown conflict resolution action: {action}", status_code=400)
    conflict.status = status_map[action]
    conflict.reviewer_decision = action
    conflict.resolution_explanation = explanation.strip()
    if conflict.status == "Resolved":
        conflict.resolved_at = datetime.now(UTC)

    db.session.commit()
    return list_conflicts(conflict.company_id)[0]
