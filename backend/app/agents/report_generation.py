from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.services.report_service import generate_esg_report


class ReportGenerationAgent(BaseAgent):
    agent_id = "report_generation"
    name = "ReportGenerationAgent"
    responsibility = (
        "Generates downloadable PDF and Excel ESG reports containing metrics, evidence references, "
        "calculations, compliance findings, and approval history."
    )
    tools = ["reportlab_pdf_builder", "openpyxl_report_builder"]
    input_schema = {"company_id": "string", "reporting_year": "number", "format": "PDF | Excel"}
    output_schema = {"id": "string", "format": "PDF | Excel", "download_url": "string"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        report_format = str(agent_input.payload.get("format", "PDF"))
        if report_format.lower() not in {"pdf", "excel"}:
            raise ValueError("Report format must be PDF or Excel")
        report = generate_esg_report(
            agent_input.company_id,
            agent_input.reporting_year,
            report_format,
        )
        return {
            "summary": f"Generated {report['format']} report for FY {agent_input.reporting_year}",
            **report,
        }
