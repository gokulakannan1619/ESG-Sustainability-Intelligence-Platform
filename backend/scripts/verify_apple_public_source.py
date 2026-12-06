from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from app import create_app
from app.extensions import db
from app.models.documents import Evidence
from app.models.identity import Company
from app.services.web_research_service import scrape_and_store_public_sources

SOURCE_URL = "https://www.apple.com/environment/"
VERIFIED_CLAIMS = {
    "75_percent_reduction_goal": re.compile(
        r"reduce our greenhouse gas emissions by 75% compared with 2015", re.IGNORECASE
    ),
    "supplier_clean_energy": re.compile(r"38 million megawatt-hours", re.IGNORECASE),
    "freshwater_savings": re.compile(
        r"saving 17 billion gallons of freshwater in 2025", re.IGNORECASE
    ),
    "water_reuse_rate": re.compile(r"water\s+reuse\s+rate.{0,40}43%", re.IGNORECASE),
    "ocean_shipping_emissions": re.compile(
        r"shipping by ocean emits 95% less carbon", re.IGNORECASE
    ),
}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="esg-apple-check-") as temp_dir:
        root = Path(temp_dir)
        app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "SQLALCHEMY_ENGINE_OPTIONS": {},
                "UPLOAD_DIR": str(root / "uploads"),
                "PROCESSED_DIR": str(root / "processed"),
                "REPORTS_DIR": str(root / "reports"),
                "CHROMA_PERSIST_DIR": str(root / "chroma"),
                "DOCUMENT_PROCESSING_ASYNC": False,
            }
        )

        class InMemoryRag:
            def __init__(self) -> None:
                self.chunks = []

            def index_chunks(self, chunks) -> None:
                self.chunks.extend(chunks)

        with app.app_context():
            db.create_all()
            company = Company(
                name="Apple Public Source Check",
                industry="Technology",
                location="Global",
                reporting_period="FY 2025",
                frameworks_json=[],
            )
            db.session.add(company)
            db.session.flush()
            company_id = company.id

            fake_rag = InMemoryRag()
            with patch("app.services.web_research_service._get_rag_engine", return_value=fake_rag):
                result = scrape_and_store_public_sources(
                    company_id=company_id,
                    reporting_year=2025,
                    urls=[SOURCE_URL],
                    max_pages=1,
                )
            evidence_rows = (
                db.session.query(Evidence).filter_by(company_id=company_id, source_type="web").all()
            )

        page_text = " ".join(
            block for source in result["sources"] for block in source["text_blocks"]
        )
        checks = {
            name: bool(pattern.search(page_text)) for name, pattern in VERIFIED_CLAIMS.items()
        }
        passed = sum(checks.values())
        report = {
            "source_url": SOURCE_URL,
            "retrieved_at": result["sources"][0]["retrieved_at"] if result["sources"] else None,
            "rendering_mode": result["rendering_mode"],
            "page_count": len(result["sources"]),
            "blocks_found": sum(source["blocks_found"] for source in result["sources"]),
            "text_blocks": sum(len(source["text_blocks"]) for source in result["sources"]),
            "blocks_truncated": any(source["blocks_truncated"] for source in result["sources"]),
            "persisted_evidence_records": len(evidence_rows),
            "rag_chunks_submitted": len(fake_rag.chunks),
            "verified_claim_checks": checks,
            "claim_coverage_pct": round(passed * 100 / len(checks), 2),
            "note": (
                "Live source-retrieval coverage, not ESG metric extraction accuracy. "
                "Persistence uses an in-memory SQLite database; RAG indexing is intercepted "
                "to count submitted chunks."
            ),
        }
    print(json.dumps(report, indent=2))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
