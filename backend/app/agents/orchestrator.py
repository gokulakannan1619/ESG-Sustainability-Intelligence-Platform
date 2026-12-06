from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent


class OrchestratorAgent(BaseAgent):
    agent_id = "orchestrator"
    name = "OrchestratorAgent"
    responsibility = (
        "Receives ESG objectives, coordinates LangGraph workflows, routes tasks, "
        "manages shared state, handles failures, and resumes from valid checkpoints."
    )
    tools = ["langgraph_router", "checkpoint_store", "workflow_state_manager"]
    input_schema = {"workflow_id": "string", "company_id": "string", "objective": "string"}
    output_schema = {"status": "string", "completed_steps": "string[]", "checkpoint_id": "string"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        return {
            "summary": f"Orchestrator initialized workflow for objective: {agent_input.objective}",
            "company_id": agent_input.company_id,
            "reporting_year": agent_input.reporting_year,
        }
