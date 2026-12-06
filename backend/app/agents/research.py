from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.services.document_service import search_evidence_records


class ResearchAgent(BaseAgent):
    agent_id = "research"
    name = "ResearchAgent"
    responsibility = (
        "Researches ESG topics, identifies useful evidence, collects relevant information, "
        "and summarizes findings with strict source citations."
    )
    tools = ["evidence_synthesizer", "citation_verifier"]
    input_schema = {"topic": "string", "company_id": "string", "reporting_year": "number"}
    output_schema = {"summary": "string", "evidence_ids": "string[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        evidence = search_evidence_records(
            query_text=agent_input.objective,
            company_id=agent_input.company_id,
            year=agent_input.reporting_year,
        )
        return {
            "summary": (
                f"Retrieved {len(evidence)} source-linked evidence records "
                f"for FY {agent_input.reporting_year}"
            ),
            "evidence_ids": [item["id"] for item in evidence],
            "evidence": evidence,
        }
