from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent


class PlannerAgent(BaseAgent):
    agent_id = "planner"
    name = "PlannerAgent"
    responsibility = (
        "Analyzes user objectives, decomposes them into evidence-backed subtasks, "
        "identifies required sources, and produces an execution plan."
    )
    tools = ["objective_decomposer", "evidence_gap_planner"]
    input_schema = {"objective": "string", "frameworks": "string[]", "reporting_year": "number"}
    output_schema = {"subtasks": "Subtask[]", "required_agents": "string[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        subtasks = [
            "extract_documents",
            "map_esg_metrics",
            "index_hybrid_rag",
            "calculate_carbon",
            "evaluate_compliance",
            "verify_evidence_and_conflicts",
            "generate_report",
        ]
        return {
            "summary": f"Decomposed objective into {len(subtasks)} traceable subtasks",
            "subtasks": subtasks,
            "required_agents": [
                "document_extraction",
                "esg_mapping",
                "rag",
                "calculation",
                "compliance",
                "verification",
                "report_generation",
            ],
        }
