from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.extensions import db
from app.models.documents import Document, Evidence, ExtractedMetric
from app.models.identity import Company
from app.models.questionnaires import Questionnaire


class PlannerAgent(BaseAgent):
    agent_id = "planner"
    name = "PlannerAgent"
    responsibility = (
        "Analyzes user objectives, decomposes them into evidence-backed subtasks, "
        "identifies required sources, and produces an execution plan."
    )
    tools = ["objective_decomposer", "evidence_gap_planner"]
    input_schema = {"objective": "string", "frameworks": "string[]", "reporting_year": "number"}
    output_schema = {
        "subtasks": "string[]",
        "required_agents": "string[]",
        "input_inventory": "object",
    }

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        company = db.session.get(Company, agent_input.company_id)
        documents = (
            db.session.query(Document)
            .filter_by(
                company_id=agent_input.company_id,
                reporting_year=agent_input.reporting_year,
            )
            .all()
        )
        metric_count = (
            db.session.query(ExtractedMetric)
            .filter_by(
                company_id=agent_input.company_id,
                reporting_year=agent_input.reporting_year,
            )
            .count()
        )
        web_evidence_count = (
            db.session.query(Evidence)
            .filter_by(
                company_id=agent_input.company_id,
                reporting_year=agent_input.reporting_year,
                source_type="web",
                is_primary=True,
            )
            .count()
        )
        questionnaire_count = (
            db.session.query(Questionnaire)
            .filter_by(
                company_id=agent_input.company_id,
                reporting_year=agent_input.reporting_year,
            )
            .count()
        )
        source_urls = agent_input.payload.get("source_urls", [])
        if not isinstance(source_urls, list):
            source_urls = []
        source_urls = [url for url in source_urls if isinstance(url, str) and url.strip()]
        pending_documents = sum(document.status != "processed" for document in documents)

        subtasks = ["search_public_sources"]
        if source_urls:
            subtasks.append(f"scrape_{len(source_urls)}_provided_public_source(s)")
        else:
            subtasks.append("scrape_search_discovered_public_sources")
        if documents:
            subtasks.append(f"extract_{pending_documents}_pending_document(s)")
        else:
            subtasks.append("check_for_uploaded_documents")
        if metric_count:
            subtasks.append(f"map_and_validate_{metric_count}_existing_metric(s)")
        else:
            subtasks.append("map_metrics_from_available_evidence")
        if web_evidence_count:
            subtasks.append(f"retrieve_{web_evidence_count}_persisted_web_evidence_record(s)")
        if questionnaire_count:
            subtasks.append(f"evaluate_{questionnaire_count}_questionnaire(s)")
        subtasks.extend(
            ["calculate_emissions", "evaluate_compliance", "verify_evidence_and_conflicts"]
        )
        subtasks.append("generate_report")

        required_agents = [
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
        return {
            "summary": (
                f"Planned {len(subtasks)} tasks for FY {agent_input.reporting_year}: "
                f"{len(documents)} document(s), {metric_count} metric(s), "
                f"{web_evidence_count} web evidence record(s), "
                f"{questionnaire_count} questionnaire(s), and {len(source_urls)} supplied URL(s)"
            ),
            "subtasks": subtasks,
            "required_agents": required_agents,
            "input_inventory": {
                "reporting_year": agent_input.reporting_year,
                "company_name": company.name if company else None,
                "frameworks": company.frameworks_json if company else [],
                "document_count": len(documents),
                "pending_document_count": pending_documents,
                "metric_count": metric_count,
                "web_evidence_count": web_evidence_count,
                "questionnaire_count": questionnaire_count,
                "source_urls": source_urls,
            },
        }
