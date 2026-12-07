from __future__ import annotations

from typing import Any

from app.agents.base import AgentInput, BaseAgent
from app.services.document_service import search_evidence_records


class RAGAgent(BaseAgent):
    agent_id = "rag"
    name = "RAGAgent"
    responsibility = (
        "Chunks evidence, generates embeddings, stores vectors in ChromaDB, builds BM25 index, "
        "performs hybrid retrieval with metadata filters, and detects duplicate evidence."
    )
    tools = ["chromadb_store", "bm25_index", "hybrid_retriever", "deduplicator"]
    input_schema = {
        "query": "string",
        "company_id": "string",
        "reporting_year": "number",
        "facility_id": "string?",
    }
    output_schema = {"grounded_evidence": "EvidenceRecord[]", "duplicate_flags": "string[]"}

    def execute(self, agent_input: AgentInput) -> dict[str, Any]:
        query = str(agent_input.payload.get("query", agent_input.objective))
        hits = search_evidence_records(
            query_text=query,
            company_id=agent_input.company_id,
            year=agent_input.reporting_year,
        )
        primary_count = sum(1 for h in hits if h.get("is_primary", True))
        return {
            "summary": (
                f"Hybrid RAG retrieved {len(hits)} evidence chunk(s) ({primary_count} primary)"
            ),
            "evidence_ids": [h["id"] for h in hits],
        }
