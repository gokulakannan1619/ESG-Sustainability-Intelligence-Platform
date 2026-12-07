from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import openpyxl
from flask import current_app
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.compliance.compliance_engine import evaluate_company_compliance
from app.exceptions.handlers import NotFoundError
from app.extensions import db
from app.models.documents import ExtractedMetric
from app.models.esg_governance import Approval, Calculation, Conflict, Report
from app.models.identity import Company


def generate_esg_report(company_id: str, reporting_year: int, report_format: str) -> dict[str, Any]:
    """Generate a real downloadable PDF or Excel ESG sustainability report."""
    company = db.session.get(Company, company_id)
    if not company:
        raise NotFoundError(f"Company {company_id} not found")

    reports_dir = Path(str(current_app.config["REPORTS_DIR"]))
    reports_dir.mkdir(parents=True, exist_ok=True)

    metrics = (
        db.session.query(ExtractedMetric)
        .filter_by(company_id=company_id, reporting_year=reporting_year)
        .all()
    )
    calculations = (
        db.session.query(Calculation)
        .filter_by(company_id=company_id, reporting_year=reporting_year)
        .all()
    )
    conflicts = db.session.query(Conflict).filter_by(company_id=company_id).all()
    compliance = evaluate_company_compliance(company_id, reporting_year)
    approvals_count = db.session.query(Approval).count()

    report_id = str(uuid.uuid4())
    ext = "pdf" if report_format.lower() == "pdf" else "xlsx"
    fmt_label = "PDF" if ext == "pdf" else "Excel"
    filename = f"esg_report_{company_id[:8]}_{reporting_year}_{report_id[:6]}.{ext}"
    output_path = reports_dir / filename

    if ext == "pdf":
        c = canvas.Canvas(str(output_path), pagesize=letter)
        y = 750
        c.setFont("Helvetica-Bold", 15)
        c.drawString(50, y, f"ESG Intelligence AI — Sustainability Report ({reporting_year})")
        y -= 24
        c.setFont("Helvetica", 10)
        c.drawString(
            50,
            y,
            (
                f"Company: {company.name} | Industry: {company.industry} "
                f"| Location: {company.location}"
            ),
        )
        y -= 18
        c.drawString(
            50,
            y,
            (
                f"Frameworks: {', '.join(company.frameworks_json)} "
                f"| Approvals Recorded: {approvals_count}"
            ),
        )
        y -= 28

        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, f"Extracted ESG Metrics ({len(metrics)})")
        y -= 16
        c.setFont("Helvetica", 9)
        for m in metrics[:15]:
            c.drawString(
                60, y, f"- [{m.category}] {m.metric_name}: {m.normalized_value} {m.normalized_unit}"
            )
            y -= 14
            if y < 80:
                c.showPage()
                y = 750

        y -= 12
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, f"Deterministic Carbon Calculations ({len(calculations)})")
        y -= 16
        c.setFont("Helvetica", 9)
        for calc in calculations[:15]:
            c.drawString(
                60,
                y,
                (
                    f"- {calc.scope} ({calc.category}): {calc.result_tco2e} tCO2e "
                    f"[{calc.factor_source} {calc.factor_version}]"
                ),
            )
            y -= 14

        y -= 12
        c.setFont("Helvetica-Bold", 12)
        c.drawString(
            50,
            y,
            f"Compliance Summary ({len(compliance)} requirements) & Conflicts ({len(conflicts)})",
        )
        c.save()
    else:
        wb = openpyxl.Workbook()
        ws_summary = wb.active
        ws_summary.title = "Executive Summary"
        ws_summary.append(["Company", company.name])
        ws_summary.append(["Industry", company.industry])
        ws_summary.append(["Reporting Year", reporting_year])
        ws_summary.append(["Frameworks", ", ".join(company.frameworks_json)])
        ws_summary.append(["Extracted Metrics Count", len(metrics)])
        ws_summary.append(["Calculations Count", len(calculations)])
        ws_summary.append(["Conflicts Count", len(conflicts)])

        ws_metrics = wb.create_sheet("ESG Metrics")
        ws_metrics.append(
            [
                "Category",
                "Metric",
                "Original Value",
                "Original Unit",
                "Normalized Value",
                "Normalized Unit",
            ]
        )
        for m in metrics:
            ws_metrics.append(
                [
                    m.category,
                    m.metric_name,
                    m.original_value,
                    m.original_unit,
                    m.normalized_value,
                    m.normalized_unit,
                ]
            )

        ws_calc = wb.create_sheet("Carbon Calculations")
        ws_calc.append(
            ["Scope", "Category", "Activity Data", "Unit", "Factor", "Source", "Result (tCO2e)"]
        )
        for calc in calculations:
            ws_calc.append(
                [
                    calc.scope,
                    calc.category,
                    calc.activity_data,
                    calc.activity_unit,
                    calc.factor_value_snapshot,
                    calc.factor_source,
                    calc.result_tco2e,
                ]
            )

        ws_comp = wb.create_sheet("Compliance")
        ws_comp.append(["Framework", "Requirement ID", "Description", "Status", "Evidence Count"])
        for item in compliance:
            ws_comp.append(
                [
                    item["framework"],
                    item["requirement_id"],
                    item["description"],
                    item["status"],
                    item["evidence_count"],
                ]
            )

        wb.save(str(output_path))

    existing = (
        db.session.query(Report)
        .filter_by(company_id=company_id, reporting_year=reporting_year, report_format=fmt_label)
        .order_by(Report.created_at.desc())
        .first()
    )
    if existing:
        existing.title = f"{company.name} — FY {reporting_year} ESG Report"
        existing.file_path = str(output_path)
        existing.status = "Ready"
        db.session.commit()
        return serialize_report(existing)

    report = Report(
        id=report_id,
        company_id=company_id,
        title=f"{company.name} — FY {reporting_year} ESG Report",
        report_format=fmt_label,
        reporting_year=reporting_year,
        version="v1.0",
        file_path=str(output_path),
        status="Ready",
    )
    db.session.add(report)
    db.session.commit()
    return serialize_report(report)


def serialize_report(r: Report) -> dict[str, Any]:
    return {
        "id": r.id,
        "company_id": r.company_id,
        "title": r.title,
        "format": r.report_format,
        "reporting_year": r.reporting_year,
        "version": r.version,
        "generated_at": r.created_at.isoformat(),
        "status": r.status,
        "download_url": f"/api/v1/reports/{r.id}/download",
    }


def list_reports(company_id: str | None = None) -> list[dict[str, Any]]:
    q = db.session.query(Report)
    if company_id:
        q = q.filter_by(company_id=company_id)
    return [serialize_report(r) for r in q.order_by(Report.created_at.desc()).all()]
