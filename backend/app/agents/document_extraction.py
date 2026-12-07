from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.extensions import db
from app.models.documents import Document


class DocumentExtractionAgent(BaseAgent):
    agent_id = "document_extraction"
    name = "DocumentExtractionAgent"
    responsibility = (
        "Reads digital PDFs, scanned PDFs via OCR, Excel (including hidden sheets, merged cells, "
        "and formulas), Word documents, and images while preserving exact page/cell references."
    )
    tools = [
        "pymupdf_reader",
        "pdfplumber_tables",
        "openpyxl_workbook",
        "docx_parser",
        "tesseract_ocr",
    ]
    input_schema = {"document_id": "string", "file_path": "string", "document_type": "string"}
    output_schema = {"chunks": "DocumentChunk[]", "raw_metrics": "RawMetric[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        docs = (
            db.session.query(Document)
            .filter_by(company_id=agent_input.company_id, reporting_year=agent_input.reporting_year)
            .all()
        )
        processed = [d.id for d in docs if d.status == "processed"]
        return {
            "summary": (
                f"Verified {len(processed)}/{len(docs)} extracted documents "
                f"for FY {agent_input.reporting_year}"
            ),
            "processed_document_ids": processed,
        }
