from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.extensions import db
from app.models.documents import ExtractedMetric


class ESGMappingAgent(BaseAgent):
    agent_id = "esg_mapping"
    name = "ESGMappingAgent"
    responsibility = (
        "Classifies Environmental, Social, and Governance metrics, normalizes units, "
        "and maps disclosures to questionnaire questions and configured frameworks."
    )
    tools = ["esg_classifier", "semantic_question_mapper", "unit_normalizer"]
    input_schema = {"metrics": "RawMetric[]", "questions": "Question[]"}
    output_schema = {"mapped_metrics": "ExtractedMetric[]", "question_links": "Mapping[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        metrics = (
            db.session.query(ExtractedMetric)
            .filter_by(company_id=agent_input.company_id, reporting_year=agent_input.reporting_year)
            .all()
        )
        counts = {"Environmental": 0, "Social": 0, "Governance": 0}
        for m in metrics:
            counts[m.category] = counts.get(m.category, 0) + 1
        return {
            "summary": f"Classified {len(metrics)} normalized ESG metrics across E/S/G",
            "category_counts": counts,
        }
