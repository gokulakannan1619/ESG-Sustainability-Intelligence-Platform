from __future__ import annotations

from typing import Any

from flask import current_app

from app.agents.base import AgentInput
from app.agents.web_scraping import WebScrapingAgent
from app.extensions import db
from app.models.documents import Evidence
from app.rag.hybrid_rag import HybridRAGEngine, IndexedDocumentChunk
from app.services.document_service import _get_rag_engine


def scrape_and_store_public_sources(
    company_id: str,
    reporting_year: int,
    urls: list[str],
    max_pages: int = 1,
) -> dict[str, Any]:
    scraper = WebScrapingAgent()
    results = [
        scraper.execute(
            AgentInput(
                workflow_id="web-research",
                company_id=company_id,
                objective="Collect publicly disclosed ESG evidence",
                reporting_year=reporting_year,
                payload={"url": url, "max_pages": max_pages},
            )
        )
        for url in urls
    ]
    return store_scraped_results(company_id, reporting_year, results)


def store_scraped_results(
    company_id: str,
    reporting_year: int,
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    sources: list[dict[str, Any]] = []
    indexed_chunks: list[IndexedDocumentChunk] = []
    stored_count = 0
    duplicate_count = 0
    primary_evidence_ids: dict[str, str] = {}
    checked_excerpts: set[str] = set()

    for result in results:
        pages = result.get("pages") or [
            {"url": result["url"], "text_blocks": result.get("text_blocks", [])}
        ]
        for page in pages:
            source_url = str(page["url"])
            page_blocks = page.get("text_blocks", [])
            saved_for_source = 0
            clean_blocks = [
                " ".join(excerpt.split())[:1500]
                for excerpt in page_blocks
                if isinstance(excerpt, str) and len(" ".join(excerpt.split())) >= 25
            ]
            pending_lookups = list(set(clean_blocks) - checked_excerpts)
            for offset in range(0, len(pending_lookups), 200):
                excerpt_batch = pending_lookups[offset : offset + 200]
                existing = (
                    db.session.query(Evidence.id, Evidence.excerpt)
                    .filter_by(
                        company_id=company_id,
                        reporting_year=reporting_year,
                        is_primary=True,
                    )
                    .filter(Evidence.excerpt.in_(excerpt_batch))
                    .all()
                )
                primary_evidence_ids.update(
                    (excerpt, evidence_id) for evidence_id, excerpt in existing
                )
            checked_excerpts.update(pending_lookups)

            for clean_excerpt in clean_blocks:
                prior_id = primary_evidence_ids.get(clean_excerpt)
                evidence = Evidence(
                    company_id=company_id,
                    source_type="web",
                    excerpt=clean_excerpt,
                    source_url=source_url,
                    reporting_year=reporting_year,
                    is_primary=prior_id is None,
                    duplicate_of_id=prior_id,
                )
                db.session.add(evidence)
                db.session.flush()
                if prior_id:
                    duplicate_count += 1
                else:
                    primary_evidence_ids[clean_excerpt] = evidence.id
                    stored_count += 1
                    saved_for_source += 1
                    indexed_chunks.append(
                        IndexedDocumentChunk(
                            chunk_id=evidence.id,
                            content=clean_excerpt,
                            metadata={
                                "company_id": company_id,
                                "reporting_year": reporting_year,
                                "source_type": "web",
                                "source_url": source_url,
                                "evidence_id": evidence.id,
                            },
                        )
                    )

            sources.append(
                {
                    "url": source_url,
                    "retrieved_at": result["retrieved_at"],
                    "text_blocks": page_blocks,
                    "blocks_found": page.get("blocks_found", len(page_blocks)),
                    "blocks_truncated": page.get("blocks_truncated", False),
                    "new_evidence_count": saved_for_source,
                }
            )

    if indexed_chunks:
        rag: HybridRAGEngine = _get_rag_engine(str(current_app.config["CHROMA_PERSIST_DIR"]))
        rag.index_chunks(indexed_chunks)

    db.session.commit()
    return {
        "company_id": company_id,
        "reporting_year": reporting_year,
        "rendering_mode": "static_html",
        "sources": sources,
        "stored_evidence_count": stored_count,
        "duplicate_evidence_count": duplicate_count,
    }
