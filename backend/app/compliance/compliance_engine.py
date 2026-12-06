from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.extensions import db
from app.models.documents import Evidence, ExtractedMetric
from app.models.esg_governance import ComplianceFramework, ComplianceResult, FrameworkRequirement

DEFAULT_FRAMEWORKS = [
    (
        "BRSR",
        "SEBI Business Responsibility and Sustainability Report",
        "2023 Core",
        [
            ("Principle 6 - E1", "Total Scope 1 and Scope 2 GHG emissions and intensity"),
            ("Principle 6 - E3", "Total water withdrawal, consumption, and discharge"),
            ("Principle 3 - E1", "Employee well-being, safety (LTIFR), and training metrics"),
        ],
    ),
    (
        "GRI",
        "GRI Universal Standards",
        "2021",
        [
            ("GRI 305-1", "Direct (Scope 1) GHG emissions"),
            ("GRI 305-2", "Energy indirect (Scope 2) GHG emissions"),
            ("GRI 303-3", "Water withdrawal by source"),
            ("GRI 403-9", "Work-related injuries and LTIFR"),
        ],
    ),
    (
        "IFRS S1",
        "ISSB General Requirements for Disclosure of Sustainability-related Financial Information",
        "2023",
        [
            ("IFRS S1-27", "Governance processes, controls, and oversight of sustainability risks"),
        ],
    ),
    (
        "IFRS S2",
        "ISSB Climate-related Disclosures",
        "2023",
        [
            ("IFRS S2-29(a)", "Absolute gross Scope 1, Scope 2, and Scope 3 GHG emissions"),
        ],
    ),
    (
        "ESRS",
        "EU European Sustainability Reporting Standards",
        "2023 Set 1",
        [
            ("ESRS E1-6", "Gross Scopes 1, 2, 3 and Total GHG emissions"),
            ("ESRS S1-14", "Health and safety metrics"),
        ],
    ),
    (
        "GHG Protocol",
        "GHG Protocol Corporate Accounting and Reporting Standard",
        "Rev. 2015",
        [
            ("GHG-CH4", "Organizational boundary and operational control definition"),
            ("GHG-CH5", "Scope 1, Scope 2 (location & market), and Scope 3 inventory"),
        ],
    ),
]


def ensure_default_frameworks() -> None:
    if db.session.query(ComplianceFramework).count() > 0:
        return
    for code, name, version, reqs in DEFAULT_FRAMEWORKS:
        fw = ComplianceFramework(code=code, name=name, version=version)
        db.session.add(fw)
        db.session.flush()
        for req_code, desc in reqs:
            db.session.add(
                FrameworkRequirement(
                    framework_id=fw.id,
                    requirement_code=req_code,
                    description=desc,
                )
            )
    db.session.commit()


def evaluate_company_compliance(
    company_id: str, reporting_year: int = 2025, framework_code: str | None = None
) -> list[dict[str, Any]]:
    """Evaluate disclosure completeness without misclassifying missing evidence."""
    ensure_default_frameworks()

    metrics = (
        db.session.query(ExtractedMetric)
        .filter_by(company_id=company_id, reporting_year=reporting_year)
        .all()
    )
    evidences = (
        db.session.query(Evidence)
        .filter_by(company_id=company_id, reporting_year=reporting_year, is_primary=True)
        .all()
    )

    fw_query = db.session.query(ComplianceFramework)
    if framework_code:
        fw_query = fw_query.filter_by(code=framework_code)
    frameworks = fw_query.all()

    results: list[dict[str, Any]] = []
    for fw in frameworks:
        reqs = db.session.query(FrameworkRequirement).filter_by(framework_id=fw.id).all()
        for req in reqs:
            keywords = [w for w in req.description.lower().split() if len(w) > 4]
            matching_ev = [
                ev for ev in evidences if any(kw in ev.excerpt.lower() for kw in keywords[:4])
            ]
            matching_metrics = [
                m for m in metrics if any(kw in m.metric_name.lower() for kw in keywords[:4])
            ]

            existing = (
                db.session.query(ComplianceResult)
                .filter_by(
                    company_id=company_id,
                    requirement_id=req.id,
                    reporting_year=reporting_year,
                )
                .first()
            )
            if not existing:
                existing = ComplianceResult(
                    company_id=company_id,
                    requirement_id=req.id,
                    reporting_year=reporting_year,
                )
                db.session.add(existing)
                db.session.flush()

            if not existing.applicable:
                status = "Not Applicable"
                notes = (
                    "Requirement marked not applicable; disclosure completeness was not evaluated."
                )
            elif not existing.material:
                status = "Not Material"
                notes = (
                    "Requirement marked non-material; disclosure completeness was not evaluated."
                )
            elif matching_ev and matching_metrics:
                status = "Disclosed"
                notes = (
                    f"Backed by {len(matching_ev)} primary evidence record(s) and "
                    f"{len(matching_metrics)} extracted metric(s)."
                )
            elif matching_ev or matching_metrics:
                status = "Partially Disclosed"
                notes = "Partial evidence or metric found; additional verification recommended."
            else:
                # Missing information is NEVER automatically classified as Potential Non-Compliance
                status = "Missing Information"
                notes = "No supporting disclosure evidence found yet for this reporting period."

            existing.status = status
            existing.evidence_ids_json = [ev.id for ev in matching_ev]
            existing.assessment_notes = notes
            existing.last_reviewed_at = datetime.now(UTC)

            results.append(
                {
                    "id": existing.id or req.id,
                    "framework": fw.code,
                    "framework_version": fw.version,
                    "requirement_id": req.requirement_code,
                    "description": req.description,
                    "applicable": existing.applicable,
                    "material": existing.material,
                    "status": status,
                    "evidence_count": len(matching_ev),
                    "assessment_notes": notes,
                    "last_reviewed_at": existing.last_reviewed_at.isoformat(),
                }
            )

    db.session.commit()
    return results
