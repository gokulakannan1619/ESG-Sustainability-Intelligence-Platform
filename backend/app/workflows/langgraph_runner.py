from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from typing import Any, TypedDict

from flask import Flask
from langgraph.graph import END, START, StateGraph
from sqlalchemy import func

from app.agents import AGENT_EXECUTOR
from app.agents.base import AgentInput
from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.agents import AgentLog, WorkflowRun
from app.models.identity import Company
from app.services.web_research_service import store_scraped_results

PIPELINE_STEPS = [
    "orchestrator",
    "planner",
    "web_search",
    "web_scraping",
    "document_extraction",
    "esg_mapping",
    "research",
    "rag",
    "calculation",
    "compliance",
    "verification",
    "report_generation",
]


class ESGWorkflowState(TypedDict, total=False):
    workflow_id: str
    company_id: str
    objective: str
    reporting_year: int
    report_format: str
    completed_steps: list[str]
    step_outputs: dict[str, Any]
    source_urls: list[str]
    fail_on_step: str | None
    failed_step: str | None
    error_message: str | None


def _persist_checkpoint(
    workflow_id: str,
    step_name: str,
    status: str,
    error_msg: str | None = None,
    duration_ms: int | None = None,
    tokens_used: int | None = None,
    retry_number: int = 0,
) -> None:
    wf = db.session.get(WorkflowRun, workflow_id)
    if not wf:
        return
    checkpoints = [cp for cp in (wf.checkpoints_json or []) if cp.get("step_name") != step_name]
    checkpoints.append(
        {
            "id": f"cp-{step_name}",
            "step_name": step_name,
            "status": status,
            "created_at": datetime.now(UTC).isoformat(),
            "duration_ms": duration_ms,
            "tokens_used": tokens_used,
            "retry_number": retry_number,
        }
    )
    wf.checkpoints_json = checkpoints
    wf.current_checkpoint = step_name
    if error_msg:
        wf.error_message = error_msg
    if retry_number:
        wf.retry_count += retry_number
    wf.token_usage = (
        db.session.query(func.sum(AgentLog.tokens_used)).filter_by(workflow_id=workflow_id).scalar()
    )
    wf.tool_calls = (
        db.session.query(AgentLog)
        .filter_by(workflow_id=workflow_id)
        .filter(AgentLog.tool_name.isnot(None))
        .count()
    )
    db.session.commit()


def _make_node(step_name: str):
    def node(state: ESGWorkflowState) -> ESGWorkflowState:
        completed = list(state.get("completed_steps", []))
        if step_name in completed:
            return state

        if state.get("failed_step"):
            return state

        wf_id = state["workflow_id"]
        if state.get("fail_on_step") == step_name:
            err = f"Recoverable step failure at '{step_name}'"
            _persist_checkpoint(wf_id, step_name, "failed", error_msg=err)
            return {**state, "failed_step": step_name, "error_message": err}

        payload: dict[str, Any] = {}
        if step_name == "planner":
            payload = {"source_urls": state.get("source_urls", [])}
        elif step_name == "web_search":
            company = db.session.get(Company, state["company_id"])
            company_name = company.name if company else ""
            payload = {
                "query": (
                    f"{company_name} {state['objective']} "
                    f"FY{state.get('reporting_year', 2025)} sustainability ESG disclosure"
                ).strip(),
                "company_name": company_name,
                "max_results": 3,
                "urls": state.get("source_urls", []),
                "allow_unavailable": state.get("fail_on_step") != "web_search",
            }
        elif step_name == "report_generation":
            payload = {"format": state.get("report_format", "PDF")}

        if step_name != "web_scraping":
            agent_input = AgentInput(
                workflow_id=wf_id,
                company_id=state["company_id"],
                objective=state["objective"],
                reporting_year=state.get("reporting_year", 2025),
                payload=payload,
            )
            max_retries = 0 if step_name == "web_search" and not state.get("source_urls") else 1
            output = AGENT_EXECUTOR.run_agent(step_name, agent_input, max_retries=max_retries)
            output_data: dict[str, Any]
            if not output.success:
                if step_name == "web_search" and state.get("fail_on_step") != "web_search":
                    output_data = {
                        "summary": (
                            "Public web search unavailable; continuing 12-agent pipeline "
                            "with local company documents and evidence"
                        ),
                        "search_available": False,
                        "search_provider": "duckduckgo",
                        "candidate_urls": state.get("source_urls", []),
                        "discovered_urls": [],
                        "search_error": output.error,
                    }
                else:
                    _persist_checkpoint(
                        wf_id,
                        step_name,
                        "failed",
                        error_msg=output.error,
                        duration_ms=output.duration_ms,
                        tokens_used=output.tokens_used,
                        retry_number=output.retry_number,
                    )
                    return {
                        **state,
                        "failed_step": step_name,
                        "error_message": output.error or "Agent execution failed",
                    }
            else:
                output_data = output.data
            duration_ms = output.duration_ms
            tokens_used = output.tokens_used
            retry_number = output.retry_number
        else:
            search_output = state.get("step_outputs", {}).get("web_search", {})
            discovered = [
                item.get("url")
                for item in search_output.get("discovered_urls", [])
                if isinstance(item, dict) and isinstance(item.get("url"), str)
            ]
            source_urls = list(dict.fromkeys([*state.get("source_urls", []), *discovered]))
            scrape_inputs = source_urls or [""]
            scrape_results: list[dict[str, Any]] = []
            durations: list[int] = []
            scrape_errors: list[str] = []
            for source_url in scrape_inputs:
                agent_input = AgentInput(
                    workflow_id=wf_id,
                    company_id=state["company_id"],
                    objective=state["objective"],
                    reporting_year=state.get("reporting_year", 2025),
                    payload={"url": source_url, "max_pages": 1} if source_url else {},
                )
                output = AGENT_EXECUTOR.run_agent(step_name, agent_input, max_retries=0)
                durations.append(output.duration_ms)
                if not output.success:
                    scrape_errors.append(output.error or "Agent execution failed")
                    continue
                if output.data.get("url"):
                    scrape_results.append(output.data)

            stored = (
                store_scraped_results(
                    state["company_id"],
                    state.get("reporting_year", 2025),
                    scrape_results,
                )
                if scrape_results
                else {"stored_evidence_count": 0, "duplicate_evidence_count": 0}
            )
            summary_msg = (
                f"Scraped {len(scrape_results)} public source page(s); "
                f"stored {stored['stored_evidence_count']} evidence block(s)"
            )
            if not scrape_results and scrape_errors:
                summary_msg = (
                    f"Skipped {len(scrape_errors)} unreachable/blocked public URL(s); "
                    "continuing pipeline with local company documents and metrics"
                )
            output_data = {
                "summary": summary_msg,
                "scrape_warnings": scrape_errors[:5],
                **stored,
            }
            duration_ms = sum(durations) or 1
            tokens_used = None
            retry_number = 0

        _persist_checkpoint(
            wf_id,
            step_name,
            "completed",
            duration_ms=duration_ms,
            tokens_used=tokens_used,
            retry_number=retry_number,
        )
        if step_name == "web_search":
            wf = db.session.get(WorkflowRun, wf_id)
            if wf:
                wf.input_payload_json = {
                    **(wf.input_payload_json or {}),
                    "discovered_urls": [
                        item["url"]
                        for item in output_data.get("discovered_urls", [])
                        if isinstance(item, dict) and isinstance(item.get("url"), str)
                    ],
                }
                db.session.commit()
        completed.append(step_name)
        outputs = dict(state.get("step_outputs", {}))
        outputs[step_name] = output_data
        return {**state, "completed_steps": completed, "step_outputs": outputs}

    return node


def build_esg_workflow_graph():
    builder = StateGraph(ESGWorkflowState)
    for step in PIPELINE_STEPS:
        builder.add_node(step, _make_node(step))

    builder.add_edge(START, PIPELINE_STEPS[0])
    for i in range(len(PIPELINE_STEPS) - 1):
        builder.add_edge(PIPELINE_STEPS[i], PIPELINE_STEPS[i + 1])
    builder.add_edge(PIPELINE_STEPS[-1], END)
    return builder.compile()


ESG_WORKFLOW_GRAPH = build_esg_workflow_graph()


def start_workflow_run(
    company_id: str,
    objective: str,
    reporting_year: int = 2025,
    source_urls: list[str] | None = None,
    report_format: str = "PDF",
    fail_on_step: str | None = None,
    run_async: bool = False,
    flask_app: Flask | None = None,
) -> WorkflowRun:
    """Create a WorkflowRun record and execute the LangGraph pipeline (sync or background)."""
    if not db.session.get(Company, company_id):
        raise NotFoundError(f"Company {company_id} not found")

    wf = WorkflowRun(
        company_id=company_id,
        objective=objective,
        status="running",
        input_payload_json={
            "source_urls": source_urls or [],
            "report_format": report_format,
            "discovered_urls": [],
        },
        agent_sequence_json=list(PIPELINE_STEPS),
        checkpoints_json=[],
    )
    db.session.add(wf)
    db.session.commit()

    def _run_graph(wf_id: str) -> None:
        start = time.perf_counter()
        row = db.session.get(WorkflowRun, wf_id)
        if not row:
            return
        initial_state: ESGWorkflowState = {
            "workflow_id": wf_id,
            "company_id": company_id,
            "objective": objective,
            "reporting_year": reporting_year,
            "report_format": report_format,
            "completed_steps": [],
            "step_outputs": {},
            "source_urls": source_urls or [],
            "fail_on_step": fail_on_step,
        }
        final_state = ESG_WORKFLOW_GRAPH.invoke(initial_state)
        row = db.session.get(WorkflowRun, wf_id)
        if not row:
            return
        row.duration_ms = max(1, int((time.perf_counter() - start) * 1000))
        if final_state.get("failed_step"):
            row.status = "failed"
            row.error_message = final_state.get("error_message")
        else:
            row.status = "completed"
            row.ended_at = datetime.now(UTC)
            row.error_message = None
        db.session.commit()

    if run_async and flask_app is not None:
        wf_id = wf.id

        def _bg() -> None:
            with flask_app.app_context():
                _run_graph(wf_id)

        threading.Thread(target=_bg, daemon=True).start()
    else:
        _run_graph(wf.id)
        db.session.refresh(wf)

    return wf


def resume_workflow_run(workflow_id: str, reporting_year: int = 2025) -> WorkflowRun:
    """Resume a failed or paused workflow from its last completed checkpoint."""
    wf = db.session.get(WorkflowRun, workflow_id)
    if not wf:
        raise NotFoundError(f"Workflow {workflow_id} not found")
    if wf.status not in ("failed", "paused"):
        raise AppError("Only failed or paused workflows can be resumed", status_code=400)

    completed_steps = [
        str(cp["step_name"])
        for cp in (wf.checkpoints_json or [])
        if cp.get("status") == "completed"
    ]
    wf.status = "running"
    wf.retry_count = wf.retry_count + 1
    wf.error_message = None
    db.session.commit()

    start = time.perf_counter()
    input_payload = wf.input_payload_json or {}
    raw_discovered_urls = input_payload.get("discovered_urls", [])
    discovered_urls = raw_discovered_urls if isinstance(raw_discovered_urls, list) else []
    raw_source_urls = input_payload.get("source_urls", [])
    source_urls = (
        [url for url in raw_source_urls if isinstance(url, str)]
        if isinstance(raw_source_urls, list)
        else []
    )
    raw_report_format = input_payload.get("report_format", "PDF")
    report_format = raw_report_format if isinstance(raw_report_format, str) else "PDF"
    final_state = ESG_WORKFLOW_GRAPH.invoke(
        {
            "workflow_id": wf.id,
            "company_id": wf.company_id,
            "objective": wf.objective,
            "reporting_year": reporting_year,
            "completed_steps": completed_steps,
            "step_outputs": {
                "web_search": {"discovered_urls": [{"url": url} for url in discovered_urls]}
            },
            "source_urls": source_urls,
            "report_format": report_format,
            "fail_on_step": None,
        }
    )

    wf = db.session.get(WorkflowRun, workflow_id)
    assert wf is not None
    wf.duration_ms = (wf.duration_ms or 0) + max(1, int((time.perf_counter() - start) * 1000))
    if final_state.get("failed_step"):
        wf.status = "failed"
        wf.error_message = final_state.get("error_message")
    else:
        wf.status = "completed"
        wf.ended_at = datetime.now(UTC)
        wf.error_message = None
    db.session.commit()
    return wf
