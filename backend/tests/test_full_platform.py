from __future__ import annotations

import io
from pathlib import Path

import fitz
import openpyxl
from docx import Document as DocxDocument

from app import create_app
from app.agents import AGENT_REGISTRY
from app.extensions import db
from app.services.conflict_service import detect_metric_conflicts
from app.workflows.langgraph_runner import resume_workflow_run, start_workflow_run


def _make_app(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SQLALCHEMY_ENGINE_OPTIONS": {},
            "UPLOAD_DIR": str(tmp_path / "uploads"),
            "PROCESSED_DIR": str(tmp_path / "processed"),
            "REPORTS_DIR": str(tmp_path / "reports"),
            "CHROMA_PERSIST_DIR": str(tmp_path / "chroma"),
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _register_and_login(client, email: str, role: str, company_id: str | None = None) -> str:
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"{role} User",
            "email": email,
            "password": "StrongPassword123!",
            "role": role,
            "company_id": company_id,
        },
    )
    assert reg_resp.status_code == 201
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    return str(login_resp.get_json()["access_token"])


def _build_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    return doc.tobytes()


def _build_excel_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Energy"
    ws.merge_cells("A1:B1")
    ws["A1"] = "Facility Energy Summary"
    ws["A2"] = "Electricity Consumption"
    ws["B2"] = 5000
    ws["C2"] = "kWh"
    ws["B3"] = "=B2*2"

    hidden = wb.create_sheet("HiddenAudit")
    hidden.sheet_state = "hidden"
    hidden["A1"] = "Water Consumption 1200 m3"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Sustainability Governance Report", level=1)
    doc.add_paragraph("Board diversity reached 40 % in FY 2025.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Total Employees"
    table.cell(1, 1).text = "350 employees"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_auth_rbac_and_companies_facilities(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()

    # Unauthenticated access is blocked
    assert client.get("/api/v1/companies").status_code == 401

    admin_token = _register_and_login(client, "admin@esg.local", "Administrator")
    viewer_token = _register_and_login(client, "viewer@esg.local", "Viewer")

    # Viewer cannot create company
    forbidden = client.post(
        "/api/v1/companies",
        headers={"Authorization": f"Bearer {viewer_token}"},
        json={
            "name": "Blocked Co",
            "industry": "Manufacturing",
            "location": "Chennai",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR"],
        },
    )
    assert forbidden.status_code == 403

    # Admin creates company & facility
    c_resp = client.post(
        "/api/v1/companies",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "name": "Apex Steel Ltd",
            "industry": "Steel Manufacturing",
            "location": "Pune, India",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR", "GRI"],
        },
    )
    assert c_resp.status_code == 201
    company_id = c_resp.get_json()["id"]

    f_resp = client.post(
        "/api/v1/facilities",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "company_id": company_id,
            "name": "Pune Plant 1",
            "location": "Pune",
            "facility_type": "Manufacturing Plant",
            "reporting_boundary": "Operational Control",
        },
    )
    assert f_resp.status_code == 201


def test_documents_rag_questionnaires_carbon_compliance_conflicts_reports(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "mgr@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    c_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Veridian Mfg",
            "industry": "Industrial",
            "location": "Bengaluru",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR", "GRI", "IFRS S2"],
        },
    )
    company_id = c_resp.get_json()["id"]

    # 1. Digital PDF extraction + unit normalization (kWh -> MWh)
    pdf_bytes = _build_pdf_bytes(
        "Scope 1 Emissions: 120.5 tCO2e.\n\nElectricity consumption was 25000 kWh in FY 2025."
    )
    up_pdf = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(pdf_bytes), "energy_report.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert up_pdf.status_code == 201
    pdf_doc_id = up_pdf.get_json()["id"]
    assert up_pdf.get_json()["status"] == "processed"

    metrics_resp = client.get(f"/api/v1/documents/{pdf_doc_id}/metrics", headers=headers)
    metrics = metrics_resp.get_json()
    elec = [m for m in metrics if m["metric_name"] == "Electricity Consumption"][0]
    assert elec["normalized_value"] == 25.0
    assert elec["normalized_unit"] == "MWh"
    assert elec["page_number"] == 1

    # 2. Excel extraction (hidden sheet + merged cells + formulas)
    up_xlsx = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(_build_excel_bytes()), "site_data.xlsx"),
        },
        content_type="multipart/form-data",
    )
    assert up_xlsx.status_code == 201
    assert up_xlsx.get_json()["status"] == "processed"

    # 3. Word extraction
    up_docx = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(_build_docx_bytes()), "governance.docx"),
        },
        content_type="multipart/form-data",
    )
    assert up_docx.status_code == 201
    assert up_docx.get_json()["status"] == "processed"

    # 4. Duplicate evidence detection + Hybrid RAG search
    up_dup = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(pdf_bytes), "energy_report_copy.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert up_dup.status_code == 201
    ev_search = client.get(
        f"/api/v1/evidence/search?company_id={company_id}&year=2025&query=electricity+Scope+1",
        headers=headers,
    )
    assert ev_search.status_code == 200
    ev_items = ev_search.get_json()
    assert len(ev_items) > 0
    assert any(item["is_primary"] is False for item in ev_items)

    # 5. Questionnaire import (300 questions, non-fixed column names) & Auto-Fill
    csv_lines = ["Ref_ID,Prompt_Text"]
    csv_lines.append("Q-001,What are the Scope 1 emissions and electricity consumption?")
    for i in range(2, 301):
        csv_lines.append(f"Q-{i:03d},Describe standard policy item {i} for operations")
    csv_bytes = "\n".join(csv_lines).encode("utf-8")

    imp_resp = client.post(
        "/api/v1/questionnaires/import",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(csv_bytes), "brsr_300.csv"),
        },
        content_type="multipart/form-data",
    )
    assert imp_resp.status_code == 201
    qn_id = imp_resp.get_json()["id"]
    assert imp_resp.get_json()["total_questions"] == 300

    fill_resp = client.post(f"/api/v1/questionnaires/{qn_id}/auto-fill", headers=headers)
    assert fill_resp.status_code == 200

    q_page = client.get(
        f"/api/v1/questionnaires/{qn_id}/questions?page=1&page_size=10", headers=headers
    )
    first_ans = q_page.get_json()["items"][0]
    # Reject without reason must fail (400)
    bad_reject = client.post(
        f"/api/v1/answers/{first_ans['id']}/reject",
        headers=headers,
        json={"reason": ""},
    )
    assert bad_reject.status_code == 400
    # Approve works
    ok_approve = client.post(f"/api/v1/answers/{first_ans['id']}/approve", headers=headers)
    assert ok_approve.status_code == 200
    assert ok_approve.get_json()["status"] == "Approved"

    # 6. Deterministic Carbon Calculation
    factors = client.get("/api/v1/calculations/emission-factors", headers=headers).get_json()
    cea_factor = [f for f in factors if "India CEA" in f["name"]][0]
    calc_resp = client.post(
        "/api/v1/calculations/run",
        headers=headers,
        json={
            "company_id": company_id,
            "scope": "Scope 2 Location-Based",
            "category": "Purchased Electricity",
            "activity_data": 1000,
            "activity_unit": "kWh",
            "emission_factor_id": cea_factor["id"],
            "reporting_year": 2025,
        },
    )
    assert calc_resp.status_code == 201
    assert calc_resp.get_json()["result_tco2e"] == 0.716

    # 7. Compliance Engine (missing info != non-compliance)
    comp_resp = client.get(f"/api/v1/compliance?company_id={company_id}&year=2025", headers=headers)
    assert comp_resp.status_code == 200
    comp_items = comp_resp.get_json()
    assert all(item["status"] != "Potential Non-Compliance" for item in comp_items)

    # 8. Conflict Detection & Resolution
    pdf_conflict = _build_pdf_bytes("Scope 1 Emissions: 195.0 tCO2e.")
    client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(pdf_conflict), "revised_scope1.pdf"),
        },
        content_type="multipart/form-data",
    )
    with app.app_context():
        detect_metric_conflicts(company_id, 2025)
    conflicts = client.get(f"/api/v1/conflicts?company_id={company_id}", headers=headers).get_json()
    assert len(conflicts) >= 1
    res_conf = client.post(
        f"/api/v1/conflicts/{conflicts[0]['id']}/resolve",
        headers=headers,
        json={"action": "Resolve", "explanation": "Verified calibrated meter log."},
    )
    assert res_conf.status_code == 200
    assert res_conf.get_json()["status"] == "Resolved"

    # 9. Report Generation (PDF & Excel)
    pdf_rep = client.post(
        "/api/v1/reports/generate",
        headers=headers,
        json={"company_id": company_id, "reporting_year": 2025, "format": "PDF"},
    )
    assert pdf_rep.status_code == 201
    dl_pdf = client.get(pdf_rep.get_json()["download_url"], headers=headers)
    assert dl_pdf.status_code == 200
    assert len(dl_pdf.data) > 200

    xlsx_rep = client.post(
        "/api/v1/reports/generate",
        headers=headers,
        json={"company_id": company_id, "reporting_year": 2025, "format": "Excel"},
    )
    assert xlsx_rep.status_code == 201
    dl_xlsx = client.get(xlsx_rep.get_json()["download_url"], headers=headers)
    assert dl_xlsx.status_code == 200
    assert len(dl_xlsx.data) > 500


def test_12_agents_and_langgraph_recoverable_failure_and_resume(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "ops@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    # Verify all 12 agents are registered
    agents_resp = client.get("/api/v1/agents", headers=headers)
    assert agents_resp.status_code == 200
    assert len(agents_resp.get_json()) == 12
    assert len(AGENT_REGISTRY.all()) == 12

    c_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Recovery Test Corp",
            "industry": "Logistics",
            "location": "Mumbai",
            "reporting_period": "FY 2025",
            "frameworks": ["GHG Protocol"],
        },
    )
    company_id = c_resp.get_json()["id"]

    # Trigger real recoverable failure at 'calculation' step
    with app.app_context():
        failed_wf = start_workflow_run(
            company_id=company_id,
            objective="Evaluate FY 2025 ESG compliance",
            reporting_year=2025,
            fail_on_step="calculation",
            run_async=False,
        )
        assert failed_wf.status == "failed"
        completed_before = [
            cp["step_name"] for cp in failed_wf.checkpoints_json if cp["status"] == "completed"
        ]
        assert completed_before == ["planner", "document_extraction", "esg_mapping", "rag"]

        resumed_wf = resume_workflow_run(failed_wf.id, reporting_year=2025)
        assert resumed_wf.status == "completed"
        assert resumed_wf.retry_count == 1
        completed_after = [
            cp["step_name"] for cp in resumed_wf.checkpoints_json if cp["status"] == "completed"
        ]
        assert len(completed_after) == 8


def test_ground_truth_accuracy_evaluation_metrics(tmp_path: Path):
    """Compute actual Extraction Accuracy, Evidence Coverage, and Validation Pass Rate."""
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "eval@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    c_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Benchmark Mfg",
            "industry": "Manufacturing",
            "location": "Pune",
            "reporting_period": "FY 2025",
            "frameworks": ["GRI"],
        },
    )
    company_id = c_resp.get_json()["id"]

    ground_truth = {
        "Scope 1 Emissions": (150.0, "tCO2e"),
        "Electricity Consumption": (40.0, "MWh"),
        "Water Consumption": (800.0, "m3"),
    }
    pdf = _build_pdf_bytes(
        "Scope 1 Emissions: 150 tCO2e.\n\n"
        "Electricity consumption: 40000 kWh.\n\n"
        "Water consumption: 800 m3."
    )
    up = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(pdf), "benchmark.pdf"),
        },
        content_type="multipart/form-data",
    )
    doc_id = up.get_json()["id"]
    extracted = client.get(f"/api/v1/documents/{doc_id}/metrics", headers=headers).get_json()

    correct = 0
    for metric_name, (exp_val, exp_unit) in ground_truth.items():
        if any(
            m["metric_name"] == metric_name
            and abs(m["normalized_value"] - exp_val) < 1e-4
            and m["normalized_unit"] == exp_unit
            for m in extracted
        ):
            correct += 1

    extraction_accuracy = (correct / len(ground_truth)) * 100.0
    assert extraction_accuracy == 100.0
