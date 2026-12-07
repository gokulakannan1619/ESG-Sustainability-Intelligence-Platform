from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Literal

from flask import Blueprint, Response, current_app, jsonify, request, send_file, stream_with_context
from sqlalchemy import case, func

from app.agents import AGENT_REGISTRY
from app.agents.base import AgentInput
from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.agents import AgentLog, WorkflowRun
from app.models.documents import Document, Evidence, ExtractedMetric
from app.models.esg_governance import (
    Approval,
    AuditLog,
    Calculation,
    ComplianceResult,
    Conflict,
    Report,
)
from app.models.identity import Company, Facility, User
from app.models.quality import QualityEvaluation
from app.models.questionnaires import Answer, Question, Questionnaire
from app.services.auth_service import check_company_access, require_auth
from app.services.conflict_service import list_conflicts
from app.services.report_service import generate_esg_report, list_reports
from app.workflows.langgraph_runner import resume_workflow_run, start_workflow_run

operations_bp = Blueprint("operations", __name__, url_prefix="/api/v1")


@operations_bp.get("/agents")
@require_auth()
def get_agents():
    log_stats = (
        db.session.query(
            AgentLog.agent_name.label("agent_name"),
            func.sum(case((AgentLog.level != "ERROR", 1), else_=0)).label("success_count"),
            func.sum(case((AgentLog.level == "ERROR", 1), else_=0)).label("failed_count"),
            func.avg(AgentLog.duration_ms).label("avg_duration"),
            func.max(AgentLog.created_at).label("last_execution"),
        )
        .group_by(AgentLog.agent_name)
        .all()
    )
    stats_by_agent = {row.agent_name: row for row in log_stats}
    agents_out = []
    for agent in AGENT_REGISTRY.all():
        stats = stats_by_agent.get(agent.name)
        agents_out.append(
            {
                "id": agent.agent_id,
                "name": agent.name,
                "responsibility": agent.responsibility,
                "registration_status": "Registered",
                "last_execution_at": (
                    stats.last_execution.isoformat() if stats and stats.last_execution else None
                ),
                "successful_executions": int(stats.success_count or 0) if stats else 0,
                "failed_executions": int(stats.failed_count or 0) if stats else 0,
                "avg_duration_ms": (
                    int(stats.avg_duration) if stats and stats.avg_duration else None
                ),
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
        "source_urls": (wf.input_payload_json or {}).get("source_urls", []),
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
    raw_year = body.get("reporting_year", 2025)
    if isinstance(raw_year, bool):
        raise AppError("reporting_year must be a positive integer", status_code=400)
    try:
        year = int(raw_year)
    except (TypeError, ValueError) as exc:
        raise AppError("reporting_year must be a positive integer", status_code=400) from exc
    run_async = bool(body.get("async", True))
    if not company_id:
        raise AppError("company_id is required", status_code=400)
    if not objective:
        raise AppError("objective is required", status_code=400)
    if year < 1900 or year > 2200:
        raise AppError("reporting_year must be between 1900 and 2200", status_code=400)
    raw_urls = body.get("source_urls", [])
    if not isinstance(raw_urls, list) or len(raw_urls) > 10:
        raise AppError("source_urls must contain no more than 10 URLs", status_code=400)
    if any(
        not isinstance(url, str) or not url.strip() or len(url.strip()) > 512 for url in raw_urls
    ):
        raise AppError(
            "Each source URL must be a non-empty string of at most 512 characters",
            status_code=400,
        )
    source_urls = [url.strip() for url in raw_urls]
    report_format = str(body.get("report_format", "PDF"))
    if report_format.lower() not in {"pdf", "excel"}:
        raise AppError("report_format must be PDF or Excel", status_code=400)
    check_company_access(company_id)
    wf = start_workflow_run(
        company_id=company_id,
        objective=objective,
        reporting_year=year,
        source_urls=source_urls,
        report_format=report_format,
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
    check_company_access(wf.company_id)
    company_names = {c.id: c.name for c in db.session.query(Company).all()}

    def event_stream():
        last_payload = None
        for _ in range(120):
            current = db.session.get(WorkflowRun, workflow_id)
            if not current:
                return
            status = current.status
            payload = json.dumps(_serialize_workflow(current, company_names))
            db.session.remove()
            if payload != last_payload:
                yield f"data: {payload}\n\n"
                last_payload = payload
            else:
                yield ": keepalive\n\n"
            if status not in ("queued", "running"):
                return
            time.sleep(1)
        yield "event: timeout\ndata: {}\n\n"

    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")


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
                    "id": log_entry.id,
                    "timestamp": log_entry.created_at.isoformat(),
                    "level": log_entry.level,
                    "log_type": log_entry.log_type,
                    "workflow_id": log_entry.workflow_id,
                    "agent_name": log_entry.agent_name,
                    "tool_name": log_entry.tool_name,
                    "message": log_entry.message,
                    "duration_ms": log_entry.duration_ms,
                    "tokens_used": log_entry.tokens_used,
                    "retry_number": log_entry.retry_number,
                }
                for log_entry in rows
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
    question_ids = {row.question_id for row in rows if row.question_id}
    q_texts = (
        {
            question.id: question.question_text
            for question in db.session.query(Question).filter(Question.id.in_(question_ids)).all()
        }
        if question_ids
        else {}
    )
    answer_rows = (
        db.session.query(Answer.id, Answer.question_id)
        .filter(Answer.question_id.in_(question_ids))
        .all()
        if question_ids
        else []
    )
    answer_questions = {answer_id: question_id for answer_id, question_id in answer_rows}
    approval_history: dict[str, list[dict[str, str | None]]] = {}
    answer_ids = [answer_id for answer_id, _ in answer_rows]
    if answer_ids:
        approvals = (
            db.session.query(Approval, User.full_name)
            .outerjoin(User, Approval.reviewer_id == User.id)
            .filter(Approval.answer_id.in_(answer_ids))
            .order_by(Approval.created_at.asc())
            .all()
        )
        for approval, reviewer_name in approvals:
            question_id = answer_questions.get(approval.answer_id)
            if question_id:
                approval_history.setdefault(question_id, []).append(
                    {
                        "decision": approval.decision,
                        "reason": approval.reason,
                        "reviewer_name": reviewer_name,
                        "created_at": approval.created_at.isoformat(),
                    }
                )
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
                    "approval_history": approval_history.get(a.question_id or "", []),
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
    conf_q = db.session.query(Conflict).filter_by(status="Open", reporting_year=year)
    met_q = db.session.query(ExtractedMetric).filter_by(reporting_year=year)

    if company_id:
        fac_q = fac_q.filter_by(company_id=company_id)
        doc_q = doc_q.filter_by(company_id=company_id)
        calc_q = calc_q.filter_by(company_id=company_id)
        conf_q = conf_q.filter_by(company_id=company_id)
        met_q = met_q.filter_by(company_id=company_id)

    web_evidence_query = db.session.query(Evidence).filter_by(
        source_type="web",
        reporting_year=year,
    )
    if company_id:
        web_evidence_query = web_evidence_query.filter_by(company_id=company_id)
    web_evidence_count = web_evidence_query.count()
    web_source_count = (
        web_evidence_query.with_entities(func.count(func.distinct(Evidence.source_url))).scalar()
        or 0
    )
    latest_web_evidence_at = web_evidence_query.with_entities(
        func.max(Evidence.created_at)
    ).scalar()

    document_count, processed_document_count = doc_q.with_entities(
        func.count(Document.id),
        func.sum(case((Document.status == "processed", 1), else_=0)),
    ).one()
    calc_rows = (
        calc_q.with_entities(Calculation.scope, func.sum(Calculation.result_tco2e))
        .group_by(Calculation.scope)
        .all()
    )
    scope_totals = {scope: round(float(total), 4) for scope, total in calc_rows}
    total_emissions = round(sum(float(total) for _, total in calc_rows), 4)

    answer_query = (
        db.session.query(Answer)
        .join(Question, Answer.question_id == Question.id)
        .join(Questionnaire, Question.questionnaire_id == Questionnaire.id)
        .filter(Questionnaire.reporting_year == year)
    )
    evidence_query = (
        db.session.query(Answer.evidence_ids_json, Questionnaire.company_id)
        .join(Question, Answer.question_id == Question.id)
        .join(Questionnaire, Question.questionnaire_id == Questionnaire.id)
        .filter(Questionnaire.reporting_year == year)
    )
    if company_id:
        answer_query = answer_query.filter(Questionnaire.company_id == company_id)
        evidence_query = evidence_query.filter(Questionnaire.company_id == company_id)
    total_questions, answered_questions = answer_query.with_entities(
        func.count(Answer.id),
        func.sum(
            case(
                (Answer.status.notin_(("Not Started", "Not Found")), 1),
                else_=0,
            )
        ),
    ).one()
    evidence_refs = evidence_query.all()
    total_questions = int(total_questions or 0)
    answered_questions = int(answered_questions or 0)
    evidence_ids = {evidence_id for refs, _ in evidence_refs for evidence_id in (refs or [])}
    evidence_owners = (
        {
            evidence_id: evidence_company_id
            for evidence_id, evidence_company_id in db.session.query(
                Evidence.id, Evidence.company_id
            )
            .filter(Evidence.id.in_(evidence_ids), Evidence.reporting_year == year)
            .all()
        }
        if evidence_ids
        else {}
    )
    ev_covered = sum(
        1
        for refs, answer_company_id in evidence_refs
        if any(
            evidence_owners.get(evidence_id) == answer_company_id for evidence_id in (refs or [])
        )
    )
    evidence_coverage_pct = (
        round((ev_covered / total_questions) * 100, 1) if total_questions > 0 else None
    )

    esg_counts = dict(
        met_q.with_entities(ExtractedMetric.category, func.count(ExtractedMetric.id))
        .group_by(ExtractedMetric.category)
        .all()
    )

    comp_rows = (
        db.session.query(ComplianceResult)
        .with_entities(ComplianceResult.status, func.count(ComplianceResult.id))
        .filter_by(company_id=company_id, reporting_year=year)
        .group_by(ComplianceResult.status)
        .all()
        if company_id
        else []
    )
    comp_counts = dict(comp_rows)

    evaluation_query = db.session.query(QualityEvaluation).filter_by(reporting_year=year)
    if company_id:
        evaluation_query = evaluation_query.filter_by(company_id=company_id)
    latest_evaluations: dict[str, QualityEvaluation] = {}
    for evaluation in evaluation_query.order_by(QualityEvaluation.created_at.desc()).all():
        latest_evaluations.setdefault(evaluation.company_id, evaluation)

    def weighted_accuracy(
        attribute: Literal["extraction_accuracy_pct", "autofill_accuracy_pct"],
    ) -> float | None:
        measured: list[tuple[float, int]] = []
        for item in latest_evaluations.values():
            if attribute == "extraction_accuracy_pct":
                score = item.extraction_accuracy_pct
                weight = item.expected_metrics
            else:
                score = item.autofill_accuracy_pct
                weight = item.expected_answers
            if score is not None and weight > 0:
                measured.append((score, weight))
        total_weight = sum(weight for _, weight in measured)
        if not total_weight:
            return None
        return round(sum(score * weight for score, weight in measured) / total_weight, 1)

    log_query = db.session.query(
        AgentLog.agent_name,
        func.count(AgentLog.id),
        func.sum(case((AgentLog.level == "ERROR", 1), else_=0)),
    )
    if company_id:
        log_query = log_query.join(WorkflowRun).filter(WorkflowRun.company_id == company_id)
    agent_activity = [
        {"agent": name, "runs": int(runs), "errors": int(errors or 0)}
        for name, runs, errors in log_query.group_by(AgentLog.agent_name)
        .order_by(func.count(AgentLog.id).desc())
        .limit(10)
        .all()
    ]

    recent_documents_query = db.session.query(Document)
    workflow_query = db.session.query(WorkflowRun)
    if company_id:
        recent_documents_query = recent_documents_query.filter_by(company_id=company_id)
        workflow_query = workflow_query.filter_by(company_id=company_id)
    recent_uploads = [
        {
            "id": doc.id,
            "company_id": doc.company_id,
            "facility_id": doc.facility_id,
            "filename": doc.filename,
            "document_type": doc.document_type,
            "file_size_bytes": doc.file_size_bytes,
            "reporting_year": doc.reporting_year,
            "status": doc.status,
            "progress_pct": doc.progress_pct,
            "error_message": doc.error_message,
            "uploaded_at": doc.created_at.isoformat(),
        }
        for doc in recent_documents_query.order_by(Document.created_at.desc()).limit(5).all()
    ]
    companies_by_id = {company.id: company.name for company in db.session.query(Company).all()}
    recent_workflows = [
        _serialize_workflow(workflow, companies_by_id)
        for workflow in workflow_query.order_by(WorkflowRun.created_at.desc()).limit(5).all()
    ]

    pending_query = (
        db.session.query(Answer, Question, Questionnaire)
        .join(Question, Answer.question_id == Question.id)
        .join(Questionnaire, Question.questionnaire_id == Questionnaire.id)
        .filter(
            Questionnaire.reporting_year == year,
            Answer.status.notin_(("Approved", "Rejected", "Not Found", "Not Started")),
        )
    )
    if company_id:
        pending_query = pending_query.filter(Questionnaire.company_id == company_id)
    pending_approvals = []
    for answer, question, questionnaire in (
        pending_query.order_by(Answer.updated_at.desc()).limit(5).all()
    ):
        evidence_rows = (
            db.session.query(Evidence)
            .filter(
                Evidence.id.in_(answer.evidence_ids_json),
                Evidence.company_id == questionnaire.company_id,
                Evidence.reporting_year == year,
            )
            .all()
            if answer.evidence_ids_json
            else []
        )
        document_ids = {item.document_id for item in evidence_rows if item.document_id}
        document_names = (
            {
                document.id: document.filename
                for document in db.session.query(Document)
                .filter(Document.id.in_(document_ids))
                .all()
            }
            if document_ids
            else {}
        )
        pending_approvals.append(
            {
                "id": answer.id,
                "questionnaire_id": questionnaire.id,
                "question_code": question.question_code,
                "question_text": question.question_text,
                "category": question.category,
                "mapped_metric": question.mapped_metric,
                "answer_text": answer.answer_text,
                "status": answer.status,
                "reporting_period": answer.reporting_period,
                "confidence": answer.confidence,
                "verification_status": answer.verification_status,
                "reviewer_status": answer.reviewer_status,
                "rejection_reason": answer.rejection_reason,
                "evidence": [
                    {
                        "id": item.id,
                        "document_id": item.document_id or "",
                        "document_name": document_names.get(item.document_id or "", "Source"),
                        "source_type": item.source_type,
                        "excerpt": item.excerpt,
                        "page_number": item.page_number,
                        "paragraph_ref": item.paragraph_ref,
                        "excel_sheet": item.excel_sheet,
                        "cell_ref": item.cell_ref,
                        "source_url": item.source_url,
                        "reporting_year": item.reporting_year,
                        "facility_name": None,
                        "is_primary": item.is_primary,
                        "duplicate_of_id": item.duplicate_of_id,
                        "relevance_score": None,
                    }
                    for item in evidence_rows
                ],
                "calculation_id": answer.calculation_id,
                "has_conflict": answer.has_conflict,
            }
        )

    unresolved_query = db.session.query(Conflict).filter(
        Conflict.reporting_year == year, Conflict.status != "Resolved"
    )
    if company_id:
        unresolved_query = unresolved_query.filter_by(company_id=company_id)
    unresolved_ids = {
        conflict_id for (conflict_id,) in unresolved_query.with_entities(Conflict.id).all()
    }
    unresolved_conflicts = [
        item for item in list_conflicts(company_id) if item["id"] in unresolved_ids
    ][:5]

    monthly_map: dict[str, dict[str, float]] = {}
    for c in calc_q.all():
        bucket = c.created_at.strftime("%Y-%m") if c.created_at else f"FY {year}"
        entry = monthly_map.setdefault(bucket, {"scope1": 0.0, "scope2": 0.0, "scope3": 0.0})
        if c.scope == "Scope 1":
            entry["scope1"] = round(entry["scope1"] + float(c.result_tco2e), 4)
        elif c.scope.startswith("Scope 2"):
            entry["scope2"] = round(entry["scope2"] + float(c.result_tco2e), 4)
        else:
            entry["scope3"] = round(entry["scope3"] + float(c.result_tco2e), 4)
    monthly_emissions = [{"month": m, **vals} for m, vals in sorted(monthly_map.items())]

    metric_q = db.session.query(ExtractedMetric).filter_by(reporting_year=year)
    if company_id:
        metric_q = metric_q.filter_by(company_id=company_id)
    metrics_rows = metric_q.all()

    resource_map: dict[str, dict[str, float]] = {}
    for m in metrics_rows:
        name_l = m.metric_name.lower()
        unit_l = m.normalized_unit.lower()
        bucket = m.created_at.strftime("%Y-%m") if m.created_at else f"FY {year}"
        r_entry = resource_map.setdefault(
            bucket, {"energy_mwh": 0.0, "water_m3": 0.0, "waste_tons": 0.0}
        )
        if ("electric" in name_l or "energy" in name_l) and unit_l == "mwh":
            r_entry["energy_mwh"] = round(r_entry["energy_mwh"] + float(m.normalized_value), 2)
        elif "water" in name_l and unit_l in {"m3", "kl"}:
            r_entry["water_m3"] = round(r_entry["water_m3"] + float(m.normalized_value), 2)
        elif ("waste" in name_l or "refrigerant" in name_l) and unit_l in {"tonnes", "tonne", "t"}:
            r_entry["waste_tons"] = round(r_entry["waste_tons"] + float(m.normalized_value), 4)
    resource_trends = [
        {"month": m, **vals}
        for m, vals in sorted(resource_map.items())
        if vals["energy_mwh"] > 0 or vals["water_m3"] > 0 or vals["waste_tons"] > 0
    ]

    return (
        jsonify(
            {
                "total_companies": total_companies,
                "total_facilities": fac_q.count(),
                "uploaded_documents": int(document_count or 0),
                "processed_documents": int(processed_document_count or 0),
                "total_questions": total_questions,
                "answered_questions": answered_questions,
                "extraction_accuracy_pct": weighted_accuracy("extraction_accuracy_pct"),
                "autofill_accuracy_pct": weighted_accuracy("autofill_accuracy_pct"),
                "evidence_coverage_pct": evidence_coverage_pct,
                "web_evidence_count": web_evidence_count,
                "web_source_count": int(web_source_count),
                "web_evidence_last_saved_at": (
                    latest_web_evidence_at.isoformat() if latest_web_evidence_at else None
                ),
                "total_emissions_tco2e": round(total_emissions, 4) if calc_rows else None,
                "open_conflicts": conf_q.count(),
                "scope_breakdown": [{"scope": k, "tco2e": v} for k, v in scope_totals.items()],
                "monthly_emissions": monthly_emissions,
                "resource_trends": resource_trends,
                "esg_distribution": [{"category": k, "count": v} for k, v in esg_counts.items()],
                "compliance_distribution": [
                    {"status": k, "count": v} for k, v in comp_counts.items()
                ],
                "agent_activity": agent_activity,
                "recent_uploads": recent_uploads,
                "pending_approvals": pending_approvals,
                "recent_workflows": recent_workflows,
                "unresolved_conflicts": unresolved_conflicts,
            }
        ),
        200,
    )


@operations_bp.put("/settings")
@require_auth(("Administrator",))
def put_settings():
    return jsonify({"status": "saved"}), 200
