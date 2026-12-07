from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.compliance.compliance_engine import evaluate_company_compliance


class ComplianceAgent(BaseAgent):
    agent_id = "compliance"
    name = "ComplianceAgent"
    responsibility = (
        "Checks applicable requirements across BRSR, GRI, IFRS S1/S2, ESRS, and GHG Protocol, "
        "evaluates materiality, and generates explainable disclosure findings."
    )
    tools = ["framework_evaluator", "materiality_checker"]
    input_schema = {"company_id": "string", "framework": "string", "reporting_year": "number"}
    output_schema = {"findings": "ComplianceRequirementResult[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        findings = evaluate_company_compliance(
            company_id=agent_input.company_id,
            reporting_year=agent_input.reporting_year,
        )
        return {
            "summary": (
                f"Evaluated {len(findings)} compliance requirement(s) across configured frameworks"
            ),
            "finding_count": len(findings),
        }
