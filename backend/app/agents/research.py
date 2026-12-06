from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.extensions import db
from app.models.documents import Evidence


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
        evs = (
            db.session.query(Evidence)
            .filter_by(company_id=agent_input.company_id, reporting_year=agent_input.reporting_year)
            .limit(20)
            .all()
        )
        return {
            "summary": f"Synthesized {len(evs)} stored evidence records for FY {agent_input.reporting_year}",
            "evidence_ids": [e.id for e in evs],
        }
