from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent


class ReportGenerationAgent(BaseAgent):
    agent_id = "report_generation"
    name = "ReportGenerationAgent"
    responsibility = (
        "Generates downloadable PDF and Excel ESG reports containing metrics, evidence references, "
        "calculations, compliance findings, and approval history."
    )
    tools = ["reportlab_pdf_builder", "openpyxl_report_builder"]
    input_schema = {"company_id": "string", "reporting_year": "number", "format": "PDF | Excel"}
    output_schema = {"report_id": "string", "file_path": "string"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        return {
            "summary": f"Prepared report payload for FY {agent_input.reporting_year}",
            "company_id": agent_input.company_id,
            "reporting_year": agent_input.reporting_year,
        }
