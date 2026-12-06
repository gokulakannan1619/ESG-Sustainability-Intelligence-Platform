from __future__ import annotations

import json
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request, send_file

from app.agents import AGENT_REGISTRY
from app.agents.base import AgentInput
from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.agents import AgentLog, WorkflowRun
from app.models.documents import Document, ExtractedMetric
from app.models.esg_governance import AuditLog, Calculation, ComplianceResult, Conflict, Report
from app.models.identity import Company, Facility
from app.models.questionnaires import Answer, Question, Questionnaire
from app.services.auth_service import check_company_access, require_auth
from app.services.report_service import generate_esg_report, list_reports
from app.workflows.langgraph_runner import resume_workflow_run, start_workflow_run

operations_bp = Blueprint("operations", __name__, url_prefix="/api/v1")


@operations_bp.get("/agents")
@require_auth()
def get_agents():
    logs = db.session.query(AgentLog).all()
    agents_out = []
    for agent in AGENT_REGISTRY.all():
        agent_logs = [l for l in logs if l.agent_name == agent.name]
        success_cnt = sum(1 for l in agent_logs if l.level != "ERROR")
        fail_cnt = sum(1 for l in agent_logs if l.level == "ERROR")
        durations = [l.duration_ms for l in agent_logs if l.duration_ms is not None]
        avg_dur = int(sum(durations) / len(durations)) if durations else None
        last_exec = agent_logs[-1].created_at.isoformat() if agent_logs else None
        agents_out.append(
            {
                "id": agent.agent_id,
                "name": agent.name,
                "responsibility": agent.responsibility,
                "registration_status": "Registered",
                "last_execution_at": last_exec,
                "successful_executions": success_cnt,
                "failed_executions": fail_cnt,
                "avg_duration_ms": avg_dur,
                "tools": agent.tools,
                "input_schema": agent.input_schema,
                "output_schema": agent.output_schema,
            }
        )
    return jsonify(agents_out), 200


@operations_bp.post("/agents/<agent_id>/run")
@require_auth(("Administrator", "Sustainability Manager"))
def run_single_agent(agent_id: str):
    body = request.get_json(silent=True) or {}
    company_id = str(body.get("company_id", "")).strip()
    objective = str(body.get("objective", f"Execute {agent_id}")).strip()
    if not company_id:
        first_company = db.session.query(Company).first()
        if not first_company:
            raise AppError("Create a company before executing agents", status_code=400)
        company_id = first_company.id
    check_company_access(company_id)

    wf = WorkflowRun(
        company_id=company_id,
        objective=objective,
        status="running",
        agent_sequence_json=[agent_id],
        checkpoints_json=[],
    )
    db.session.add(wf)
    db.session.commit()

    agent = AGENT_REGISTRY.get(agent_id)
    if not agent:
        raise NotFoundError(f"Agent {agent_id} not registered")
    out = agent.run(AgentInput(workflow_id=wf.id, company_id=company_id, objective=objective))
    wf.status = "completed" if out.success else "failed"
    wf.duration_ms = out.duration_ms
    wf.error_message = out.error
    db.session.commit()
    return jsonify({"workflow_id": wf.id, "result": out.model_dump()}), 200


def _serialize_workflow(wf: WorkflowRun, company_names: dict[str, str]) -> dict[str, object]:
    return {
        "id": wf.id,
        "company_id": wf.company_id,
        "company_name": company_names.get(wf.company_id, wf.company_id),
        "objective": wf.objective,
        "status": wf.status,
        "agent_sequence": wf.agent_sequence_json,
        "started_at": wf.started_at.isoformat(),
        "ended_at": wf.ended_at.isoformat() if wf.ended_at else None,
        "duration_ms": wf.duration_ms,
        "token_usage": wf.token_usage,
        "tool_calls": wf.tool_calls,
        "retry_count": wf.retry_count,
        "error_message": wf.error_message,
        "measurable_cost_usd": wf.measurable_cost_usd,
        "can_resume": wf.status in ("failed", "paused"),
        "checkpoints": wf.checkpoints_json,
    }


@operations_bp.get("/workflows")
@require_auth()
def get_workflows():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    q = db.session.query(WorkflowRun)
    if company_id:
        q = q.filter_by(company_id=company_id)
    company_names = {c.id: c.name for c in db.session.query(Company).all()}
    rows = q.order_by(WorkflowRun.created_at.desc()).all()
    return jsonify([_serialize_workflow(w, company_names) for w in rows]), 200


@operations_bp.post("/workflows/start")
@require_auth(("Administrator", "Sustainability Manager"))
def post_start_workflow():
    body = request.get_json(silent=True) or {}
    company_id = str(body.get("company_id", "")).strip()
    objective = str(body.get("objective", "Full ESG Pipeline")).strip()
    year = int(body.get("reporting_year", 2025))
    run_async = bool(body.get("async", True))
    fail_on_step = body.get("fail_on_step")
    if not company_id:
        raise AppError("company_id is required", status_code=400)
    check_company_access(company_id)
    wf = start_workflow_run(
        company_id=company_id,
        objective=objective,
        reporting_year=year,
        fail_on_step=fail_on_step,
        run_async=run_async,
        flask_app=current_app._get_current_object(),  # type: ignore[attr-defined]
    )
    company_names = {c.id: c.name for c in db.session.query(Company).all()}
    return jsonify(_serialize_workflow(wf, company_names)), 202 if run_async else 200


@operations_bp.post("/workflows/<workflow_id>/resume")
@require_auth(("Administrator", "Sustainability Manager"))
def post_resume_workflow(workflow_id: str):
    wf = resume_workflow_run(workflow_id)
    company_names = {c.id: c.name for c in db.session.query(Company).all()}
    return jsonify(_serialize_workflow(wf, company_names)), 200


@operations_bp.get("/workflows/<workflow_id>/stream")
@require_auth()
def stream_workflow(workflow_id: str):
    wf = db.session.get(WorkflowRun, workflow_id)
    if not wf:
        raise NotFoundError(f"Workflow {workflow_id} not found")
    company_names = {c.id: c.name for c in db.session.query(Company).all()}
    payload = json.dumps(_serialize_workflow(wf, company_names))
    return Response(f"data: {payload}\n\n", mimetype="text/event-stream")


@operations_bp.get("/logs")
@require_auth()
def get_logs():
    level = request.args.get("level")
    agent_name = request.args.get("agent_name")
    workflow_id = request.args.get("workflow_id")
    q = db.session.query(AgentLog)
    if level:
        q = q.filter_by(level=level)
    if agent_name:
        q = q.filter_by(agent_name=agent_name)
    if workflow_id:
        q = q.filter_by(workflow_id=workflow_id)
    rows = q.order_by(AgentLog.created_at.desc()).limit(200).all()
    return (
        jsonify(
            [
                {
                    "id": l.id,
                    "timestamp": l.created_at.isoformat(),
                    "level": l.level,
                    "log_type": l.log_type,
                    "workflow_id": l.workflow_id,
                    "agent_name": l.agent_name,
                    "tool_name": l.tool_name,
                    "message": l.message,
                    "duration_ms": l.duration_ms,
                }
                for l in rows
            ]
        ),
        200,
    )


@operations_bp.get("/reports")
@require_auth()
def get_reports():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    return jsonify(list_reports(company_id)), 200


@operations_bp.post("/reports/generate")
@require_auth(("Administrator", "Sustainability Manager"))
def post_generate_report():
    body = request.get_json(silent=True) or {}
    company_id = str(body.get("company_id", "")).strip()
    year = int(body.get("reporting_year", 2025))
    fmt = str(body.get("format", "PDF"))
    if not company_id:
        raise AppError("company_id is required", status_code=400)
    check_company_access(company_id)
    return jsonify(generate_esg_report(company_id, year, fmt)), 201


@operations_bp.get("/reports/<report_id>/download")
@require_auth()
def download_report(report_id: str):
    report = db.session.get(Report, report_id)
    if not report or not Path(report.file_path).exists():
        raise NotFoundError(f"Report {report_id} not found")
    check_company_access(report.company_id)
    return send_file(report.file_path, as_attachment=True)


@operations_bp.get("/audit")
@require_auth()
def get_audit():
    company_id = request.args.get("company_id")
    if company_id:
        check_company_access(company_id)
    q = db.session.query(AuditLog)
    if company_id:
        q = q.filter_by(company_id=company_id)
    rows = q.order_by(AuditLog.created_at.desc()).limit(200).all()
    q_texts = {question.id: question.question_text for question in db.session.query(Question).all()}
    return (
        jsonify(
            [
                {
                    "id": a.id,
                    "question_id": a.question_id or "",
                    "question_text": q_texts.get(a.question_id or "", "General ESG Audit"),
                    "workflow_id": a.workflow_id or "—",
                    "agent_task": a.agent_task,
                    "source_document": a.source_document or "—",
                    "evidence_ref": a.evidence_ref or "—",
                    "extracted_metric": a.extracted_metric or "—",
                    "calculation_ref": a.calculation_ref,
                    "verification_status": a.verification_status,
                    "approval_status": a.approval_status,
                    "reviewer_name": a.reviewer_name,
                    "final_answer_summary": a.final_answer_summary or "",
                    "updated_at": a.updated_at.isoformat(),
                }
                for a in rows
            ]
        ),
        200,
    )


@operations_bp.get("/dashboard/summary")
@require_auth()
def get_dashboard_summary():
    company_id = request.args.get("company_id")
    year = int(request.args.get("year", "2025"))
    if company_id:
        check_company_access(company_id)

    total_companies = db.session.query(Company).count()
    fac_q = db.session.query(Facility)
    doc_q = db.session.query(Document)
    calc_q = db.session.query(Calculation).filter_by(reporting_year=year)
    conf_q = db.session.query(Conflict).filter_by(status="Open")
    met_q = db.session.query(ExtractedMetric).filter_by(reporting_year=year)
    qn_q = db.session.query(Questionnaire).filter_by(reporting_year=year)

    if company_id:
        fac_q = fac_q.filter_by(company_id=company_id)
        doc_q = doc_q.filter_by(company_id=company_id)
        calc_q = calc_q.filter_by(company_id=company_id)
        conf_q = conf_q.filter_by(company_id=company_id)
        met_q = met_q.filter_by(company_id=company_id)
        qn_q = qn_q.filter_by(company_id=company_id)

    docs = doc_q.all()
    processed_docs = [d for d in docs if d.status == "processed"]
    calcs = calc_q.all()
    metrics = met_q.all()
    qns = qn_q.all()

    qn_ids = [q.id for q in qns]
    answers = (
        db.session.query(Answer)
        .join(Question, Answer.question_id == Question.id)
        .filter(Question.questionnaire_id.in_(qn_ids))
        .all()
        if qn_ids
        else []
    )
    total_questions = len(answers)
    answered_questions = sum(1 for a in answers if a.status not in ("Not Started", "Not Found"))
    ev_covered = sum(1 for a in answers if a.evidence_ids_json)
    evidence_coverage_pct = (
        round((ev_covered / total_questions) * 100, 1) if total_questions > 0 else None
    )

    scope_totals: dict[str, float] = {}
    for c in calcs:
        scope_totals[c.scope] = round(scope_totals.get(c.scope, 0.0) + c.result_tco2e, 4)

    esg_counts: dict[str, int] = {}
    for m in metrics:
        esg_counts[m.category] = esg_counts.get(m.category, 0) + 1

    comp_rows = (
        db.session.query(ComplianceResult)
        .filter_by(company_id=company_id, reporting_year=year)
        .all()
        if company_id
        else []
    )
    comp_counts: dict[str, int] = {}
    for r in comp_rows:
        comp_counts[r.status] = comp_counts.get(r.status, 0) + 1

    return (
        jsonify(
            {
                "total_companies": total_companies,
                "total_facilities": fac_q.count(),
                "uploaded_documents": len(docs),
                "processed_documents": len(processed_docs),
                "total_questions": total_questions,
                "answered_questions": answered_questions,
                "extraction_accuracy_pct": None,
                "autofill_accuracy_pct": None,
                "evidence_coverage_pct": evidence_coverage_pct,
                "total_emissions_tco2e": (
                    round(sum(c.result_tco2e for c in calcs), 4) if calcs else None
                ),
                "open_conflicts": conf_q.count(),
                "scope_breakdown": [{"scope": k, "tco2e": v} for k, v in scope_totals.items()],
                "monthly_emissions": [],
                "resource_trends": [],
                "esg_distribution": [{"category": k, "count": v} for k, v in esg_counts.items()],
                "compliance_distribution": [
                    {"status": k, "count": v} for k, v in comp_counts.items()
                ],
                "agent_activity": [],
                "recent_uploads": [],
                "pending_approvals": [],
                "recent_workflows": [],
                "unresolved_conflicts": [],
            }
        ),
        200,
    )


@operations_bp.put("/settings")
@require_auth(("Administrator",))
def put_settings():
    return jsonify({"status": "saved"}), 200
