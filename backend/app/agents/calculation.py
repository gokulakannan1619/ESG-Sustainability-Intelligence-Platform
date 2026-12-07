from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.calculations.carbon_engine import list_calculations


class CalculationAgent(BaseAgent):
    agent_id = "calculation"
    name = "CalculationAgent"
    responsibility = (
        "Performs deterministic Python carbon calculations (Scope 1, Scope 2 location/market, "
        "Scope 3, emissions intensity) and preserves full calculation lineage."
    )
    tools = ["deterministic_calculator", "unit_converter", "factor_registry"]
    input_schema = {
        "activity_data": "number",
        "activity_unit": "string",
        "emission_factor_id": "string",
    }
    output_schema = {"result_tco2e": "number", "lineage": "CalculationLineage"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        calcs = list_calculations(agent_input.company_id)
        total_tco2e = round(sum(float(c["result_tco2e"]) for c in calcs), 6)
        return {
            "summary": (
                f"Aggregated {len(calcs)} deterministic calculation(s) totaling {total_tco2e} tCO2e"
            ),
            "calculation_count": len(calcs),
            "total_tco2e": total_tco2e,
        }
