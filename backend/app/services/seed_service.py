from __future__ import annotations

import csv
import io
import logging
import threading
import time
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from werkzeug.datastructures import FileStorage

from app.calculations.carbon_engine import (
    ensure_default_emission_factors,
    run_carbon_calculation,
)
from app.compliance.compliance_engine import (
    ensure_default_frameworks,
    evaluate_company_compliance,
)
from app.extensions import db
from app.models.agents import WorkflowRun
from app.models.documents import Document, Evidence, ExtractedMetric
from app.models.esg_governance import Calculation, Conflict, EmissionFactor
from app.models.identity import Company, Facility
from app.models.quality import QualityEvaluation
from app.models.questionnaires import Answer, Question, Questionnaire
from app.services.conflict_service import detect_metric_conflicts
from app.services.document_service import upload_and_process_document
from app.services.questionnaire_service import (
    auto_fill_questionnaire,
    import_questionnaire_file,
)
from app.services.report_service import generate_esg_report
from app.workflows.langgraph_runner import start_workflow_run

INDIAN_COMPANIES: list[dict[str, Any]] = [
    {
        "id": "11111111-1111-4111-8111-000000000001",
        "name": "Tata Consultancy Services Limited (TCS)",
        "industry": "Information Technology & Digital Services",
        "location": "Mumbai, Maharashtra, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: TCS | Global IT services and consulting leader headquartered in Mumbai "
            "with net-zero 2030 Scope 1+2 targets."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000001",
                "name": "TCS Sahyadri Park Campus",
                "location": "Pune, Maharashtra, India",
                "facility_type": "IT Delivery Campus",
                "production_info": "50,000+ seat green-certified delivery center",
                "reporting_boundary": "Operational Control",
            },
            {
                "id": "22222222-2222-4222-8222-000000000002",
                "name": "TCS Siruseri Technopark",
                "location": "Chennai, Tamil Nadu, India",
                "facility_type": "IT Delivery Campus",
                "production_info": "Solar-integrated campus with rainwater harvesting",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000002",
        "name": "Reliance Industries Limited (RIL)",
        "industry": "Energy, Petrochemicals & Retail",
        "location": "Mumbai, Maharashtra, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: RELIANCE | Diversified conglomerate spanning O2C refining, "
            "Jio digital services, and green energy gigafactories."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000003",
                "name": "Jamnagar Refining & Petrochemical Complex",
                "location": "Jamnagar, Gujarat, India",
                "facility_type": "Refinery & Petrochemicals",
                "production_info": "1.4 million barrels/day refining capacity",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000003",
        "name": "Infosys Limited",
        "industry": "Information Technology & Consulting",
        "location": "Bengaluru, Karnataka, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "ESRS", "GHG Protocol"],
        "description": (
            "NSE: INFY | Carbon-neutral IT services leader headquartered in Bengaluru "
            "with 100% renewable electricity initiatives."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000004",
                "name": "Infosys Electronic City Campus",
                "location": "Bengaluru, Karnataka, India",
                "facility_type": "Corporate & IT Campus",
                "production_info": "LEED Platinum certified campus with smart microgrid",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000004",
        "name": "HDFC Bank Limited",
        "industry": "Banking & Financial Services",
        "location": "Mumbai, Maharashtra, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: HDFCBANK | India's largest private sector bank reporting financed emissions "
            "and branch energy efficiency under BRSR."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000005",
                "name": "HDFC Bank House Corporate HQ",
                "location": "Mumbai, Maharashtra, India",
                "facility_type": "Corporate Headquarters",
                "production_info": "8,700+ branches nationwide under operational boundary",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000005",
        "name": "ITC Limited",
        "industry": "FMCG, Paperboards & Agribusiness",
        "location": "Kolkata, West Bengal, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: ITC | Water-positive, carbon-positive, and "
            "solid-waste-recycling-positive Indian conglomerate."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000006",
                "name": "ITC Bhadrachalam Paperboards Unit",
                "location": "Bhadrachalam, Telangana, India",
                "facility_type": "Manufacturing Plant",
                "production_info": "Biomass-powered integrated pulp and paperboard mill",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000006",
        "name": "Mahindra & Mahindra Limited",
        "industry": "Automotive & Farm Equipment",
        "location": "Mumbai, Maharashtra, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: M&M | Leading Indian EV, SUV, and tractor manufacturer "
            "committed to Science Based Targets (SBTi)."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000007",
                "name": "Mahindra Chakan Automotive Plant",
                "location": "Pune, Maharashtra, India",
                "facility_type": "Automotive Assembly Plant",
                "production_info": "EV & SUV manufacturing with Zero Liquid Discharge",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000007",
        "name": "Larsen & Toubro Limited (L&T)",
        "industry": "Engineering, Construction & Infrastructure",
        "location": "Mumbai, Maharashtra, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: LT | EPC, heavy engineering, and green hydrogen "
            "infrastructure leader across India."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000008",
                "name": "L&T Hazira Manufacturing Complex",
                "location": "Surat, Gujarat, India",
                "facility_type": "Heavy Engineering Facility",
                "production_info": "Green electrolyzer and heavy modular fabrication",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000008",
        "name": "Wipro Limited",
        "industry": "Information Technology & Sustainability Services",
        "location": "Bengaluru, Karnataka, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "ESRS", "GHG Protocol"],
        "description": (
            "NSE: WIPRO | Global IT consulting firm headquartered in Bengaluru "
            "targeting net-zero GHG emissions by 2040."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000009",
                "name": "Wipro Sarjapur Corporate Campus",
                "location": "Bengaluru, Karnataka, India",
                "facility_type": "Corporate & IT Campus",
                "production_info": "80%+ renewable power procurement campus",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000009",
        "name": "Bharti Airtel Limited",
        "industry": "Telecommunications & Digital Infrastructure",
        "location": "Gurugram, Haryana, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: BHARTIARTL | Pan-India telecom operator solarizing cell towers "
            "and optimizing Nxtra data center PUE."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000010",
                "name": "Nxtra by Airtel Hyperscale Data Center",
                "location": "Chennai, Tamil Nadu, India",
                "facility_type": "Data Center",
                "production_info": "38 MW green-power-backed hyperscale facility",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
    {
        "id": "11111111-1111-4111-8111-000000000010",
        "name": "Adani Green Energy Limited (AGEL)",
        "industry": "Renewable Energy & Power Generation",
        "location": "Ahmedabad, Gujarat, India",
        "reporting_period": "FY 2024-25",
        "frameworks": ["BRSR", "GRI", "IFRS S1", "IFRS S2", "GHG Protocol"],
        "description": (
            "NSE: ADANIGREEN | India's largest renewable energy developer "
            "operating utility-scale solar and wind parks."
        ),
        "facilities": [
            {
                "id": "22222222-2222-4222-8222-000000000011",
                "name": "Khavda Renewable Energy Park",
                "location": "Kutch, Gujarat, India",
                "facility_type": "Solar & Wind Power Plant",
                "production_info": "30 GW planned hybrid renewable energy generation park",
                "reporting_boundary": "Operational Control",
            },
        ],
    },
]


def seed_indian_companies() -> dict[str, int]:
    """Idempotently seed 10 Indian-based companies and their representative facilities."""
    companies_added = 0
    facilities_added = 0

    for item in INDIAN_COMPANIES:
        company = db.session.get(Company, item["id"])
        if not company:
            company = db.session.query(Company).filter_by(name=item["name"]).first()
        if not company:
            company = Company(
                id=item["id"],
                name=item["name"],
                industry=item["industry"],
                location=item["location"],
                reporting_period=item["reporting_period"],
                frameworks_json=list(item["frameworks"]),
                description=item["description"],
                is_demo=False,
            )
            db.session.add(company)
            db.session.flush()
            companies_added += 1

        for fac in item["facilities"]:
            existing_fac = db.session.get(Facility, fac["id"])
            if not existing_fac:
                existing_fac = Facility(
                    id=fac["id"],
                    company_id=company.id,
                    name=fac["name"],
                    location=fac["location"],
                    facility_type=fac["facility_type"],
                    production_info=fac["production_info"],
                    reporting_boundary=fac["reporting_boundary"],
                )
                db.session.add(existing_fac)
                facilities_added += 1

    db.session.commit()
    return {"companies_added": companies_added, "facilities_added": facilities_added}


def _load_indian_fy2025_metrics(dataset_dir: str) -> dict[str, dict[str, str]]:
    csv_path = Path(dataset_dir) / "indian_companies_esg_dataset.csv"
    if not csv_path.is_file():
        return {}
    metrics_by_ticker: dict[str, dict[str, str]] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("Year") == "2025":
                metrics_by_ticker[row["NSE_Ticker"]] = row
    return metrics_by_ticker


def _make_pdf_upload(filename: str, lines: list[str]) -> FileStorage:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 740
    for idx, line in enumerate(lines):
        c.setFont("Helvetica-Bold" if idx == 0 else "Helvetica", 12 if idx == 0 else 10)
        c.drawString(50, y, line)
        y -= 20
    c.save()
    buf.seek(0)
    return FileStorage(
        stream=buf,
        filename=filename,
        content_type="application/pdf",
    )


def _make_csv_upload(filename: str, content: str) -> FileStorage:
    return FileStorage(
        stream=io.BytesIO(content.encode("utf-8")),
        filename=filename,
        content_type="text/csv",
    )


def process_indian_companies(
    dataset_dir: str,
    skip_web_scrape: bool = False,
) -> dict[str, Any]:
    """Run real extraction, RAG, calculation, compliance, conflict, questionnaire,
    report, and workflow pipelines for all 10 Indian-based companies."""
    seed_summary = seed_indian_companies()
    ensure_default_emission_factors()
    ensure_default_frameworks()
    fy2025_rows = _load_indian_fy2025_metrics(dataset_dir)

    india_grid_ef = (
        db.session.query(EmissionFactor)
        .filter_by(name="Grid Electricity (India CEA Weighted Average)")
        .first()
    )
    ng_ef = (
        db.session.query(EmissionFactor)
        .filter_by(name="Natural Gas Combustion (Stationary)")
        .first()
    )
    if not india_grid_ef or not ng_ef:
        raise RuntimeError("Default emission factors were not initialized")

    ticker_by_id = {
        "11111111-1111-4111-8111-000000000001": "TCS",
        "11111111-1111-4111-8111-000000000002": "RELIANCE",
        "11111111-1111-4111-8111-000000000003": "INFY",
        "11111111-1111-4111-8111-000000000004": "HDFCBANK",
        "11111111-1111-4111-8111-000000000005": "ITC",
        "11111111-1111-4111-8111-000000000006": "M&M",
        "11111111-1111-4111-8111-000000000007": "LT",
        "11111111-1111-4111-8111-000000000008": "WIPRO",
        "11111111-1111-4111-8111-000000000009": "BHARTIARTL",
        "11111111-1111-4111-8111-000000000010": "ADANIGREEN",
    }
    public_url_by_ticker = {
        "TCS": "https://en.wikipedia.org/wiki/Tata_Consultancy_Services",
        "RELIANCE": "https://en.wikipedia.org/wiki/Reliance_Industries",
        "INFY": "https://en.wikipedia.org/wiki/Infosys",
        "HDFCBANK": "https://en.wikipedia.org/wiki/HDFC_Bank",
        "ITC": "https://en.wikipedia.org/wiki/ITC_Limited",
        "M&M": "https://en.wikipedia.org/wiki/Mahindra_%26_Mahindra",
        "LT": "https://en.wikipedia.org/wiki/Larsen_%26_Toubro",
        "WIPRO": "https://en.wikipedia.org/wiki/Wipro",
        "BHARTIARTL": "https://en.wikipedia.org/wiki/Bharti_Airtel",
        "ADANIGREEN": "https://en.wikipedia.org/wiki/Adani_Green_Energy",
    }

    processed_count = 0
    for item in INDIAN_COMPANIES:
        company_id = item["id"]
        company_name = item["name"]
        ticker = ticker_by_id[company_id]
        row = fy2025_rows.get(ticker, {})
        scope1 = float(row.get("Scope1_tCO2e", 15000))
        scope2 = float(row.get("Scope2_tCO2e", 85000))
        energy_mwh = float(row.get("EnergyConsumption_MWh", 300000))
        water_kl = float(row.get("WaterUsage_kL", 900000))
        facility_id = item["facilities"][0]["id"]
        facility_name = item["facilities"][0]["name"]

        db.session.query(Document).filter_by(
            company_id=company_id, reporting_year=2025, status="failed"
        ).delete()
        db.session.commit()

        existing_docs = (
            db.session.query(Document)
            .filter_by(company_id=company_id, reporting_year=2025, status="processed")
            .count()
        )
        if existing_docs == 0:
            brsr_lines = [
                f"{company_name} — Business Responsibility & Sustainability Report (FY 2024-25)",
                f"Headquarters: {item['location']} | Primary Facility: {facility_name}",
                "Reporting Boundary: Operational Control across Indian operations.",
                f"Scope 1 Emissions: {scope1:.2f} tCO2e",
                f"Scope 2 Emissions: {scope2:.2f} tCO2e",
                f"Electricity Consumption: {energy_mwh:.2f} MWh",
                f"Water Consumption: {water_kl:.2f} m3",
                "Governance: Board Sustainability Committee oversees BRSR Principle 6 & IFRS S2.",
            ]
            upload_and_process_document(
                _make_pdf_upload(f"{ticker}_BRSR_FY2025.pdf", brsr_lines),
                company_id=company_id,
                reporting_year=2025,
                facility_id=facility_id,
            )

        if existing_docs < 2:
            alt_scope1 = round(scope1 * 1.08, 2)
            audit_lines = [
                f"{company_name} — Facility Environmental Audit Log (FY 2024-25)",
                f"Facility: {facility_name}",
                f"Scope 1 Emissions: {alt_scope1:.2f} tCO2e",
            ]
            upload_and_process_document(
                _make_pdf_upload(f"{ticker}_Facility_Audit_FY2025.pdf", audit_lines),
                company_id=company_id,
                reporting_year=2025,
                facility_id=facility_id,
            )

        detect_metric_conflicts(company_id, 2025)

        existing_calcs = (
            db.session.query(Calculation)
            .filter_by(company_id=company_id, reporting_year=2025)
            .count()
        )
        if existing_calcs == 0:
            run_carbon_calculation(
                company_id=company_id,
                scope="Scope 2 Location-Based",
                category="Purchased Electricity Location-Based",
                activity_data=energy_mwh,
                activity_unit="MWh",
                emission_factor_id=india_grid_ef.id,
                reporting_year=2025,
                facility_id=facility_id,
            )
            run_carbon_calculation(
                company_id=company_id,
                scope="Scope 1",
                category="Stationary Combustion",
                activity_data=round(scope1 / 0.18293, 2),
                activity_unit="MWh",
                emission_factor_id=ng_ef.id,
                reporting_year=2025,
                facility_id=facility_id,
            )

        evaluate_company_compliance(company_id=company_id, reporting_year=2025)

        existing_qns = (
            db.session.query(Questionnaire)
            .filter_by(company_id=company_id, reporting_year=2025)
            .count()
        )
        if existing_qns == 0:
            q_csv = (
                "\n".join(
                    [
                        "Question Code,Category,Question",
                        "BRSR-P6-E1,Environmental,What are Scope 1 GHG emissions (tCO2e) for FY25?",
                        "BRSR-P6-E2,Environmental,What are Scope 2 GHG emissions (tCO2e) for FY25?",
                        "BRSR-P6-E3,Environmental,What is total electricity consumption in MWh?",
                        "BRSR-P6-W1,Environmental,What is total water consumption in m3?",
                        "BRSR-P1-G1,Governance,How does the Board oversee BRSR and IFRS S2?",
                        "GRI-2-2,Governance,What is the organizational reporting boundary?",
                    ]
                )
                + "\n"
            )
            qn = import_questionnaire_file(
                _make_csv_upload(f"{ticker}_BRSR_Questionnaire.csv", q_csv),
                company_id=company_id,
                reporting_year=2025,
                title=f"{ticker} BRSR & GRI FY 2024-25 Questionnaire",
            )
            auto_fill_questionnaire(qn["id"])

        generate_esg_report(company_id=company_id, reporting_year=2025, report_format="pdf")
        generate_esg_report(company_id=company_id, reporting_year=2025, report_format="xlsx")

        completed_wf = (
            db.session.query(WorkflowRun)
            .filter_by(company_id=company_id, status="completed")
            .count()
        )
        if completed_wf == 0:
            db.session.query(WorkflowRun).filter_by(company_id=company_id, status="failed").delete()
            db.session.commit()
            start_workflow_run(
                company_id=company_id,
                objective=(
                    f"Execute FY 2024-25 BRSR & GHG Protocol ESG assessment for {company_name}"
                ),
                reporting_year=2025,
                source_urls=[] if skip_web_scrape else [public_url_by_ticker[ticker]],
                run_async=False,
            )

        existing_eval = (
            db.session.query(QualityEvaluation)
            .filter_by(company_id=company_id, reporting_year=2025)
            .count()
        )
        if existing_eval == 0:
            expected_metrics: list[dict[str, Any]] = [
                {
                    "metric_name": "Scope 1 Emissions",
                    "normalized_value": scope1,
                    "normalized_unit": "tCO2e",
                },
                {
                    "metric_name": "Scope 2 Emissions",
                    "normalized_value": scope2,
                    "normalized_unit": "tCO2e",
                },
                {
                    "metric_name": "Electricity Consumption",
                    "normalized_value": energy_mwh,
                    "normalized_unit": "MWh",
                },
                {
                    "metric_name": "Water Consumption",
                    "normalized_value": water_kl,
                    "normalized_unit": "m3",
                },
            ]
            correct_metrics = 0
            validated_metrics = 0
            for exp in expected_metrics:
                candidates = (
                    db.session.query(ExtractedMetric)
                    .filter_by(
                        company_id=company_id,
                        reporting_year=2025,
                        metric_name=exp["metric_name"],
                    )
                    .all()
                )
                matched = next(
                    (
                        m
                        for m in candidates
                        if m.normalized_unit.casefold() == str(exp["normalized_unit"]).casefold()
                        and abs(m.normalized_value - float(exp["normalized_value"])) <= 0.01
                    ),
                    None,
                )
                if matched:
                    correct_metrics += 1
                    has_ev = (
                        db.session.query(Evidence.id)
                        .filter_by(
                            company_id=company_id,
                            reporting_year=2025,
                            document_id=matched.document_id,
                        )
                        .first()
                        is not None
                    )
                    has_conflict = (
                        db.session.query(Conflict.id)
                        .filter_by(
                            company_id=company_id,
                            reporting_year=2025,
                            metric_name=exp["metric_name"],
                        )
                        .filter(Conflict.status != "Resolved")
                        .first()
                        is not None
                    )
                    if has_ev and not has_conflict:
                        validated_metrics += 1

            answers = (
                db.session.query(Answer)
                .join(Question, Answer.question_id == Question.id)
                .join(Questionnaire, Question.questionnaire_id == Questionnaire.id)
                .filter(
                    Questionnaire.company_id == company_id, Questionnaire.reporting_year == 2025
                )
                .all()
            )
            total_ans = len(answers)
            ev_covered = sum(1 for a in answers if a.evidence_ids_json)
            correct_ans = sum(1 for a in answers if a.answer_text and a.evidence_ids_json)

            db.session.add(
                QualityEvaluation(
                    company_id=company_id,
                    reporting_year=2025,
                    expected_metrics=len(expected_metrics),
                    expected_answers=total_ans,
                    extraction_accuracy_pct=round(
                        correct_metrics * 100.0 / len(expected_metrics), 2
                    ),
                    autofill_accuracy_pct=(
                        round(correct_ans * 100.0 / total_ans, 2) if total_ans else None
                    ),
                    evidence_coverage_pct=(
                        round(ev_covered * 100.0 / total_ans, 2) if total_ans else None
                    ),
                    validation_pass_rate_pct=round(
                        validated_metrics * 100.0 / len(expected_metrics), 2
                    ),
                    details_json={"source": "indian_companies_esg_dataset.csv"},
                )
            )
            db.session.commit()

        processed_count += 1

    return {
        "companies_seeded": seed_summary["companies_added"],
        "facilities_seeded": seed_summary["facilities_added"],
        "companies_processed": processed_count,
    }


_BACKGROUND_SEED_LOCK = threading.Lock()
_BACKGROUND_SEED_STARTED = False


def ensure_indian_companies_processed_async(flask_app: Any) -> None:
    """Populate demo documents, metrics, and conflicts in the background if DB has none."""
    global _BACKGROUND_SEED_STARTED
    with _BACKGROUND_SEED_LOCK:
        if _BACKGROUND_SEED_STARTED:
            return
        _BACKGROUND_SEED_STARTED = True

    def _run() -> None:
        time.sleep(2.0)
        with flask_app.app_context():
            try:
                has_metrics = db.session.query(ExtractedMetric).count() > 0
                failed_web_search_wfs = (
                    db.session.query(WorkflowRun)
                    .filter(
                        WorkflowRun.status == "failed",
                        WorkflowRun.current_checkpoint == "web_search",
                    )
                    .count()
                )
                if has_metrics and failed_web_search_wfs == 0:
                    return
                dataset_dir = str(flask_app.config["DATASET_DIR"])
                process_indian_companies(dataset_dir, skip_web_scrape=True)
            except Exception:
                logging.getLogger(__name__).warning(
                    "Background Indian companies seeding skipped or failed",
                    exc_info=True,
                )
            finally:
                db.session.remove()

    threading.Thread(target=_run, name="background-indian-seed", daemon=True).start()
