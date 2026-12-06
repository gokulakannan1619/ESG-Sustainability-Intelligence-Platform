from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.services.conflict_service import detect_metric_conflicts


class VerificationAgent(BaseAgent):
    agent_id = "verification"
    name = "VerificationAgent"
    responsibility = (
        "Verifies source references, reporting years, units, facility boundaries, actual vs. "
        "estimated flags, detects conflicting values, and escalates unresolved findings."
    )
    tools = ["citation_checker", "conflict_detector", "boundary_validator"]
    input_schema = {"answer_id": "string", "evidence": "EvidenceRecord[]"}
    output_schema = {"verified": "boolean", "conflicts": "ConflictRecord[]", "flags": "string[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        conflicts = detect_metric_conflicts(
            company_id=agent_input.company_id,
            reporting_year=agent_input.reporting_year,
        )
        return {
            "summary": f"Verification scan completed; {len(conflicts)} conflict(s) flagged",
            "conflict_count": len(conflicts),
        }
