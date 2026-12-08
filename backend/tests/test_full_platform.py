from __future__ import annotations

import io
from pathlib import Path

import fitz
import openpyxl
from docx import Document as DocxDocument

from app import create_app
from app.agents import AGENT_REGISTRY
from app.agents.base import AgentInput
from app.agents.planner import PlannerAgent
from app.extensions import db
from app.models.documents import Document, Evidence, ExtractedMetric
from app.models.identity import Role, User, UserRole
from app.models.questionnaires import Answer, Question, Questionnaire
from app.models.security import SecurityAuditEvent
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
            "DOCUMENT_PROCESSING_ASYNC": False,
        }
    )
    with app.app_context():
        db.create_all()
    return app


def _register_and_login(client, email: str, role: str, company_id: str | None = None) -> str:
    csrf_token = client.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    csrf_headers = {"X-CSRF-Token": csrf_token}
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": f"{role} User",
            "email": email,
            "password": "StrongPassword123!",
        },
        headers=csrf_headers,
    )
    assert reg_resp.status_code == 201
    with client.application.app_context():
        user = db.session.query(User).filter_by(email=email).one()
        db.session.query(UserRole).filter_by(user_id=user.id).delete()
        selected_role = db.session.query(Role).filter_by(name=role).one()
        db.session.add(UserRole(user_id=user.id, role_id=selected_role.id, company_id=company_id))
        db.session.commit()
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
        headers=csrf_headers,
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


def test_questionnaire_import_prefers_question_text_over_question_code(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "questionnaire-import@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    company = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Questionnaire Import Test",
            "industry": "Manufacturing",
            "location": "India",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR"],
        },
    )
    company_id = company.get_json()["id"]
    csv_bytes = (
        b"question_code,category,question_text\n"
        b'ESG-ENV-01,Environmental,"What was the reported energy intensity?"\n'
    )

    imported = client.post(
        "/api/v1/questionnaires/import",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (io.BytesIO(csv_bytes), "public_report_questions.csv"),
        },
        content_type="multipart/form-data",
    )
    assert imported.status_code == 201

    questionnaire_id = imported.get_json()["id"]
    questions = client.get(
        f"/api/v1/questionnaires/{questionnaire_id}/questions",
        headers=headers,
    )
    item = questions.get_json()["items"][0]
    assert item["question_code"] == "ESG-ENV-01"
    assert item["question_text"] == "What was the reported energy intensity?"
    assert item["category"] == "Environmental"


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


def test_cookie_sessions_require_csrf_and_rotate_refresh_tokens(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    csrf_less = app.test_client()
    assert (
        csrf_less.post(
            "/api/v1/auth/login",
            json={"email": "nobody@esg.local", "password": "StrongPassword123!"},
        ).status_code
        == 403
    )
    csrf_token = client.get("/api/v1/auth/csrf").get_json()["csrf_token"]
    csrf_headers = {"X-CSRF-Token": csrf_token}
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Privilege Attempt",
                "email": "privilege@esg.local",
                "password": "StrongPassword123!",
                "role": "Administrator",
                "company_id": "untrusted-company",
            },
            headers=csrf_headers,
        ).status_code
        == 422
    )

    registration = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Least Privilege",
            "email": "least-privilege@esg.local",
            "password": "StrongPassword123!",
        },
        headers=csrf_headers,
    )
    assert registration.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "least-privilege@esg.local", "password": "StrongPassword123!"},
        headers=csrf_headers,
    )
    assert login.status_code == 200
    assert "HttpOnly" in login.headers.get("Set-Cookie", "")
    access_token = login.get_json()["access_token"]
    assert client.get("/api/v1/auth/me").get_json()["role"] == "Administrator"

    original_refresh = next(
        cookie.split(";", 1)[0].split("=", 1)[1]
        for cookie in login.headers.getlist("Set-Cookie")
        if cookie.startswith("esg_refresh=")
    )
    refreshed = client.post("/api/v1/auth/refresh", headers=csrf_headers)
    assert refreshed.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200

    replay_client = app.test_client()
    replay_client.set_cookie("esg_refresh", original_refresh, path="/api/v1/auth")
    replay_client.set_cookie("esg_csrf", csrf_token, path="/")
    replay = replay_client.post("/api/v1/auth/refresh", headers=csrf_headers)
    assert replay.status_code == 401

    assert client.post("/api/v1/auth/logout", headers=csrf_headers).status_code == 200
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
        ).status_code
        == 401
    )
    with app.app_context():
        event_types = {event.event_type for event in db.session.query(SecurityAuditEvent).all()}
        assert {"auth.login", "auth.refresh", "auth.logout"}.issubset(event_types)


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
    audit_items = client.get(f"/api/v1/audit?company_id={company_id}", headers=headers).get_json()
    autofill_audit = [item for item in audit_items if item["agent_task"] == "QuestionnaireAutoFill"]
    review_audit = [item for item in audit_items if item["agent_task"] == "HumanReview"]
    assert autofill_audit
    assert any(
        item["source_document"] != "—" and item["evidence_ref"] != "—" for item in autofill_audit
    )
    assert review_audit[0]["reviewer_name"]
    assert review_audit[0]["approval_history"][0]["decision"] == "Approve"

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
    for invalid_calculation in (
        {"scope": "Scope 1", "reporting_year": 2025, "activity_data": 1000},
        {"scope": "Scope 2 Market-Based", "reporting_year": 2025, "activity_data": 1000},
        {"scope": "Scope 2 Location-Based", "reporting_year": 2020, "activity_data": 1000},
        {"scope": "Scope 2 Location-Based", "reporting_year": 0, "activity_data": 1000},
        {"scope": "Scope 2 Location-Based", "reporting_year": 2025, "activity_data": "NaN"},
        {"scope": "Scope 2 Location-Based", "reporting_year": 2025, "activity_data": True},
    ):
        response = client.post(
            "/api/v1/calculations/run",
            headers=headers,
            json={
                "company_id": company_id,
                "category": "Purchased Electricity",
                "activity_unit": "kWh",
                "emission_factor_id": cea_factor["id"],
                **invalid_calculation,
            },
        )
        assert response.status_code == 400

    # 7. Compliance Engine (missing info != non-compliance)
    comp_resp = client.get(f"/api/v1/compliance?company_id={company_id}&year=2025", headers=headers)
    assert comp_resp.status_code == 200
    comp_items = comp_resp.get_json()
    assert all(item["status"] != "Potential Non-Compliance" for item in comp_items)
    missing_rationale = client.put(
        f"/api/v1/compliance/{comp_items[0]['id']}/assessment",
        headers=headers,
        json={"applicable": False, "material": True},
    )
    assert missing_rationale.status_code == 400
    no_applicability = client.put(
        f"/api/v1/compliance/{comp_items[0]['id']}/assessment",
        headers=headers,
        json={"applicable": False, "material": True, "rationale": "Outside operating boundary"},
    )
    assert no_applicability.status_code == 200
    non_material = client.put(
        f"/api/v1/compliance/{comp_items[1]['id']}/assessment",
        headers=headers,
        json={"applicable": True, "material": False, "rationale": "Below defined threshold"},
    )
    assert non_material.status_code == 200
    assessed = client.get(
        f"/api/v1/compliance?company_id={company_id}&year=2025", headers=headers
    ).get_json()
    assert "Not Applicable" in {item["status"] for item in assessed}
    assert "Not Material" in {item["status"] for item in assessed}
    compliance_audit = client.get(
        f"/api/v1/audit?company_id={company_id}", headers=headers
    ).get_json()
    assert any(
        item["agent_task"] == "ComplianceAssessment" and item["reviewer_name"]
        for item in compliance_audit
    )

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
        metrics = (
            db.session.query(ExtractedMetric)
            .filter_by(company_id=company_id, reporting_year=2025, metric_name="Scope 1 Emissions")
            .all()
        )
        metrics[0].normalized_unit = "kgCO2e"
        metrics[0].data_quality = "Estimated"
        db.session.commit()
        detect_metric_conflicts(company_id, 2025)
    conflicts = client.get(f"/api/v1/conflicts?company_id={company_id}", headers=headers).get_json()
    assert len(conflicts) >= 1
    assert any(
        "Normalized unit mismatch" in conflict["difference_summary"] for conflict in conflicts
    )
    bad_resolution = client.post(
        f"/api/v1/conflicts/{conflicts[0]['id']}/resolve",
        headers=headers,
        json={"action": "Unknown", "explanation": "Investigated."},
    )
    assert bad_resolution.status_code == 400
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


def test_12_agents_and_langgraph_recoverable_failure_and_resume(tmp_path: Path, monkeypatch):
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

    def fake_scrape(self, agent_input):
        source_url = agent_input.payload["url"]
        return {
            "summary": "Extracted one live-source evidence block",
            "url": source_url,
            "retrieved_at": "2026-12-06T15:00:00+00:00",
            "text_blocks": ["The company reports renewable electricity use."],
            "pages": [
                {
                    "url": source_url,
                    "text_blocks": ["The company reports renewable electricity use."],
                }
            ],
        }

    monkeypatch.setattr("app.agents.web_scraping.WebScrapingAgent.execute", fake_scrape)

    def fake_search(self, agent_input):
        return {
            "summary": "No additional test sources discovered",
            "search_available": True,
            "search_provider": "test",
            "candidate_urls": agent_input.payload.get("urls", []),
            "discovered_urls": [],
        }

    monkeypatch.setattr("app.agents.web_search.WebSearchAgent.execute", fake_search)

    # Trigger real recoverable failure at 'calculation' step
    with app.app_context():
        failed_wf = start_workflow_run(
            company_id=company_id,
            objective="Evaluate FY 2025 ESG compliance",
            reporting_year=2025,
            source_urls=["https://example.com/sustainability"],
            fail_on_step="calculation",
            run_async=False,
        )
        assert failed_wf.status == "failed"
        assert failed_wf.input_payload_json["source_urls"] == ["https://example.com/sustainability"]
        assert (
            db.session.query(Evidence).filter_by(company_id=company_id, source_type="web").count()
            == 1
        )
        completed_before = [
            cp["step_name"] for cp in failed_wf.checkpoints_json if cp["status"] == "completed"
        ]
        assert completed_before == [
            "orchestrator",
            "planner",
            "web_search",
            "web_scraping",
            "document_extraction",
            "esg_mapping",
            "research",
            "rag",
        ]
        assert failed_wf.tool_calls == 8
        assert failed_wf.token_usage is None

        resumed_wf = resume_workflow_run(failed_wf.id, reporting_year=2025)
        assert resumed_wf.status == "completed"
        assert resumed_wf.retry_count == 1
        assert resumed_wf.tool_calls == 12
        completed_after = [
            cp["step_name"] for cp in resumed_wf.checkpoints_json if cp["status"] == "completed"
        ]
        assert len(completed_after) == 12
        assert all(
            checkpoint["duration_ms"] > 0
            for checkpoint in resumed_wf.checkpoints_json
            if checkpoint["status"] == "completed"
        )
        workflow_id = resumed_wf.id

    stream_response = client.get(
        f"/api/v1/workflows/{workflow_id}/stream", headers=headers, buffered=True
    )
    assert stream_response.status_code == 200
    assert "text/event-stream" in stream_response.mimetype
    assert '"status": "completed"' in stream_response.get_data(as_text=True)


def test_planner_builds_plan_from_company_year_and_supplied_sources(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "planner@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}
    company = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Planning Test Corp",
            "industry": "Technology",
            "location": "Global",
            "reporting_period": "FY 2025",
            "frameworks": ["GRI"],
        },
    ).get_json()

    with app.app_context():
        plan_without_source = PlannerAgent().execute(
            AgentInput(
                workflow_id="planner-test",
                company_id=company["id"],
                objective="Review environmental disclosures",
                reporting_year=2025,
            )
        )
        plan_with_source = PlannerAgent().execute(
            AgentInput(
                workflow_id="planner-test",
                company_id=company["id"],
                objective="Review environmental disclosures",
                reporting_year=2025,
                payload={"source_urls": ["https://example.com/esg"]},
            )
        )

    assert plan_without_source["subtasks"] != plan_with_source["subtasks"]
    assert "scrape_1_provided_public_source(s)" in plan_with_source["subtasks"]
    assert plan_with_source["input_inventory"]["company_name"] == "Planning Test Corp"
    assert plan_with_source["input_inventory"]["frameworks"] == ["GRI"]
    assert plan_with_source["input_inventory"]["source_urls"] == ["https://example.com/esg"]


def test_synthetic_pdf_metric_parser_regression(tmp_path: Path):
    """Verify deterministic parsing only; this fixture is not a real-world benchmark."""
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


def test_ground_truth_endpoint_persists_measured_scores(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "quality-eval@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}
    company = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Quality Evaluation Test",
            "industry": "Manufacturing",
            "location": "Pune",
            "reporting_period": "FY 2025",
            "frameworks": ["GRI"],
        },
    ).get_json()
    upload = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company["id"],
            "reporting_year": "2025",
            "file": (
                io.BytesIO(_build_pdf_bytes("Scope 1 Emissions: 150 tCO2e.")),
                "quality-benchmark.pdf",
            ),
        },
        content_type="multipart/form-data",
    )
    assert upload.status_code == 201
    with app.app_context():
        evidence = db.session.query(Evidence).filter_by(company_id=company["id"]).one()
        questionnaire = Questionnaire(
            company_id=company["id"],
            title="Verified quality labels",
            reporting_year=2025,
            total_questions=1,
        )
        db.session.add(questionnaire)
        db.session.flush()
        question = Question(
            questionnaire_id=questionnaire.id,
            question_code="GHG-01",
            question_text="What are Scope 1 emissions?",
        )
        db.session.add(question)
        db.session.flush()
        question_id = question.id
        db.session.add(
            Answer(
                question_id=question.id,
                answer_text="Emissions are 150 tCO2e.",
                status="Pending Review",
                reporting_period="FY 2025",
                evidence_ids_json=[evidence.id],
            )
        )
        db.session.commit()

    response = client.post(
        "/api/v1/evaluations/ground-truth",
        headers=headers,
        json={
            "company_id": company["id"],
            "reporting_year": 2025,
            "expected_metrics": [
                {
                    "metric_name": "Scope 1 Emissions",
                    "normalized_value": 150,
                    "normalized_unit": "tCO2e",
                },
                {
                    "metric_name": "Scope 1 Emissions",
                    "normalized_value": 100,
                    "normalized_unit": "tCO2e",
                },
            ],
            "expected_answers": [
                {
                    "question_id": question_id,
                    "answer": "Emissions are 150 tCO2e.",
                }
            ],
        },
    )

    assert response.status_code == 201
    result = response.get_json()
    assert result["extraction_accuracy_pct"] == 50.0
    assert result["autofill_accuracy_pct"] == 100.0
    assert result["evidence_coverage_pct"] == 100.0
    assert result["validation_pass_rate_pct"] == 50.0
    assert result["expected_metrics"] == 2

    dashboard = client.get(
        f"/api/v1/dashboard/summary?company_id={company['id']}&year=2025",
        headers=headers,
    )
    assert dashboard.status_code == 200
    summary = dashboard.get_json()
    assert summary["extraction_accuracy_pct"] == 50.0
    assert summary["autofill_accuracy_pct"] == 100.0
    assert summary["recent_uploads"][0]["filename"] == "quality-benchmark.pdf"
    assert summary["pending_approvals"][0]["answer_text"] == "Emissions are 150 tCO2e."


def test_public_web_research_persists_source_linked_deduplicated_evidence(
    tmp_path: Path, monkeypatch
):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "web-research@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}
    company = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Public Research Test",
            "industry": "Technology",
            "location": "Global",
            "reporting_period": "FY 2025",
            "frameworks": ["GRI"],
        },
    ).get_json()

    class FakeRag:
        def __init__(self):
            self.chunks = []

        def index_chunks(self, chunks):
            self.chunks.extend(chunks)

    fake_rag = FakeRag()
    monkeypatch.setattr("app.services.web_research_service._get_rag_engine", lambda _path: fake_rag)

    def fake_execute(self, agent_input):
        url = agent_input.payload["url"]
        return {
            "url": url,
            "retrieved_at": "2026-12-06T15:00:00+00:00",
            "text_blocks": ["Scope 1 emissions were 120 tCO2e."],
            "pages": [
                {"url": url, "text_blocks": ["Scope 1 emissions were 120 tCO2e."]},
                {
                    "url": f"{url}?page=2",
                    "text_blocks": [
                        "Scope 1 emissions were 120 tCO2e.",
                        "Renewable electricity reached 80 percent.",
                    ],
                },
            ],
        }

    monkeypatch.setattr("app.services.web_research_service.WebScrapingAgent.execute", fake_execute)
    response = client.post(
        "/api/v1/web-research/scrape",
        headers=headers,
        json={
            "company_id": company["id"],
            "reporting_year": 2025,
            "urls": ["https://example.com/sustainability"],
            "max_pages": 2,
        },
    )

    assert response.status_code == 201
    result = response.get_json()
    assert result["stored_evidence_count"] == 2
    assert result["duplicate_evidence_count"] == 1
    assert result["rendering_mode"] == "static_html"
    assert [source["url"] for source in result["sources"]] == [
        "https://example.com/sustainability",
        "https://example.com/sustainability?page=2",
    ]
    assert len(fake_rag.chunks) == 2
    with app.app_context():
        evidence = db.session.query(Evidence).filter_by(company_id=company["id"]).all()
        assert len(evidence) == 3
        assert sum(not row.is_primary for row in evidence) == 1
        assert all(row.source_type == "web" and row.source_url for row in evidence)

    dashboard = client.get(
        f"/api/v1/dashboard/summary?company_id={company['id']}&year=2025",
        headers=headers,
    )
    assert dashboard.status_code == 200
    summary = dashboard.get_json()
    assert summary["web_evidence_count"] == 3
    assert summary["web_source_count"] == 2
    assert summary["web_evidence_last_saved_at"]


def test_document_upload_returns_accepted_while_processing_is_queued(tmp_path: Path, monkeypatch):
    app = _make_app(tmp_path)
    app.config["DOCUMENT_PROCESSING_ASYNC"] = True
    client = app.test_client()
    token = _register_and_login(client, "async@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}
    company_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Async Upload Corp",
            "industry": "Manufacturing",
            "location": "Chennai",
            "reporting_period": "FY 2025",
            "frameworks": ["GHG Protocol"],
        },
    )
    company_id = company_resp.get_json()["id"]

    class QueuedExecutor:
        def submit(self, target):
            return None

    monkeypatch.setattr("app.services.document_service._DOCUMENT_PROCESSOR", QueuedExecutor())
    response = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (
                io.BytesIO(_build_pdf_bytes("Scope 1 emissions: 10 tCO2e.")),
                "report.pdf",
            ),
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 202
    result = response.get_json()
    assert result["status"] == "processing"
    assert result["progress_pct"] == 5
    with app.app_context():
        stored_doc = db.session.get(Document, result["id"])
        assert stored_doc is not None
        assert stored_doc.status == "processing"


def test_workflow_completes_when_public_web_search_times_out(tmp_path: Path, monkeypatch):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "searchfallback@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    c_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Fallback Industries",
            "industry": "Manufacturing",
            "location": "Chennai",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR", "GRI"],
        },
    )
    company_id = c_resp.get_json()["id"]

    def failing_search(self, agent_input):
        raise RuntimeError("Public web search is unavailable: ConnectTimeoutError")

    monkeypatch.setattr("app.agents.web_search.WebSearchAgent.execute", failing_search)

    with app.app_context():
        wf = start_workflow_run(
            company_id=company_id,
            objective="Assess local FY 2025 ESG metrics",
            reporting_year=2025,
            source_urls=[],
            run_async=False,
        )
        assert wf.status == "completed"
        assert wf.error_message is None
        completed = [cp["step_name"] for cp in wf.checkpoints_json if cp["status"] == "completed"]
        assert len(completed) == 12


def test_retry_document_with_missing_file_returns_clear_error(tmp_path: Path):
    app = _make_app(tmp_path)
    client = app.test_client()
    token = _register_and_login(client, "retryfile@esg.local", "Administrator")
    headers = {"Authorization": f"Bearer {token}"}

    c_resp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Retry Corp",
            "industry": "Energy",
            "location": "Mumbai",
            "reporting_period": "FY 2025",
            "frameworks": ["BRSR"],
        },
    )
    company_id = c_resp.get_json()["id"]

    up_resp = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        data={
            "company_id": company_id,
            "reporting_year": "2025",
            "file": (
                io.BytesIO(_build_pdf_bytes("Scope 1 emissions: 42 tCO2e.")),
                "missing_after_restart.pdf",
            ),
        },
        content_type="multipart/form-data",
    )
    assert up_resp.status_code == 201
    doc_id = up_resp.get_json()["id"]

    with app.app_context():
        doc = db.session.get(Document, doc_id)
        assert doc is not None
        Path(doc.storage_path).unlink(missing_ok=True)

    retry_resp = client.post(f"/api/v1/documents/{doc_id}/retry", headers=headers)
    assert retry_resp.status_code == 400
    assert "re-upload" in retry_resp.get_json()["message"]

    with app.app_context():
        doc = db.session.get(Document, doc_id)
        assert doc is not None
        assert doc.status == "failed"
        assert doc.progress_pct == 0
