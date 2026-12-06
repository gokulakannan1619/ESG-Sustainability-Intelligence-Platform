from __future__ import annotations

import hashlib
import importlib.util
import logging
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import chromadb
import numpy as np
from chromadb.api.types import Documents, Embeddable, EmbeddingFunction, Embeddings, Metadata
from rank_bm25 import BM25Okapi

logger = logging.getLogger(__name__)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


class LocalDeterministicEmbedder(EmbeddingFunction[Documents]):
    """Deterministic 256-dim n-gram hash embedder used when SentenceTransformers is unavailable."""

    def __init__(self, dims: int = 256) -> None:
        self.dims = dims

    def __call__(self, input: Documents) -> Embeddings:
        vectors: Embeddings = []
        for text in input:
            vec = [0.0] * self.dims
            tokens = _tokenize(text)
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:2], "big") % self.dims
                sign = 1.0 if (digest[2] & 1) == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append(np.asarray([v / norm for v in vec], dtype=np.float32))
        return vectors


def build_embedding_function(model_name: str = "all-MiniLM-L6-v2") -> EmbeddingFunction[Documents]:
    """Use SentenceTransformers locally, falling back to deterministic embeddings."""
    if importlib.util.find_spec("sentence_transformers") is not None:
        try:
            from chromadb.utils import embedding_functions

            return embedding_functions.SentenceTransformerEmbeddingFunction(model_name=model_name)
        except Exception:
            logger.exception(
                "Could not initialize SentenceTransformers; using local hash embeddings"
            )
    else:
        logger.info("SentenceTransformers is unavailable; using local hash embeddings")
    return LocalDeterministicEmbedder()


@dataclass
class IndexedDocumentChunk:
    chunk_id: str
    content: str
    metadata: dict[str, Any]


class HybridRAGEngine:
    """Combines persistent ChromaDB vector retrieval with BM25 lexical scoring via RRF."""

    def __init__(self, persist_dir: str, collection_name: str = "esg_evidence") -> None:
        Path(persist_dir).mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.embedding_fn = build_embedding_function()
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=cast(
                EmbeddingFunction[Embeddable],
                self.embedding_fn,
            ),
        )

    def index_chunks(self, chunks: list[IndexedDocumentChunk]) -> None:
        if not chunks:
            return
        ids = [c.chunk_id for c in chunks]
        docs = [c.content for c in chunks]
        metas: list[Metadata] = []
        for chunk in chunks:
            metadata = {
                key: value
                for key, value in chunk.metadata.items()
                if value is None or isinstance(value, str | int | float | bool)
            }
            metas.append(metadata)
        self.collection.upsert(ids=ids, documents=docs, metadatas=metas)

    def search(
        self,
        query: str,
        candidates: list[dict[str, Any]],
        top_k: int = 8,
        company_id: str | None = None,
        reporting_year: int | None = None,
        facility_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Run hybrid ChromaDB + BM25 search over metadata-filtered evidence candidates."""
        if not candidates or not query.strip():
            return candidates[:top_k]

        # 1. BM25 lexical ranking over SQL-filtered candidates
        corpus = [_tokenize(str(c.get("excerpt", ""))) for c in candidates]
        bm25 = BM25Okapi(corpus)
        bm25_scores = bm25.get_scores(_tokenize(query))
        bm25_ranked = sorted(
            range(len(candidates)),
            key=lambda idx: bm25_scores[idx],
            reverse=True,
        )

        # 2. Vector ranking via ChromaDB
        where_clauses: list[dict[str, Any]] = []
        if company_id:
            where_clauses.append({"company_id": company_id})
        if reporting_year is not None:
            where_clauses.append({"reporting_year": reporting_year})
        if facility_id:
            where_clauses.append({"facility_id": facility_id})

        where_filter: dict[str, Any] | None = None
        if len(where_clauses) == 1:
            where_filter = where_clauses[0]
        elif len(where_clauses) > 1:
            where_filter = {"$and": where_clauses}

        vector_rank_by_chunk: dict[str, int] = {}
        try:
            res = self.collection.query(
                query_texts=[query],
                n_results=min(max(top_k * 2, 10), max(len(candidates), 1)),
                where=where_filter,
            )
            ids = (res.get("ids") or [[]])[0]
            for rank, chunk_id in enumerate(ids):
                vector_rank_by_chunk[str(chunk_id)] = rank + 1
        except Exception:
            logger.warning("Vector retrieval failed; ranking results with BM25 only", exc_info=True)
            vector_rank_by_chunk = {}

        # 3. Reciprocal Rank Fusion (RRF)
        k_rrf = 60.0
        bm25_rank_by_idx = {idx: rank + 1 for rank, idx in enumerate(bm25_ranked)}
        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, item in enumerate(candidates):
            bm25_rank = bm25_rank_by_idx.get(idx, len(candidates) + 1)
            vector_id = item.get("chunk_id") or item.get("id", "")
            vec_rank = vector_rank_by_chunk.get(str(vector_id), len(candidates) + 1)
            rrf_score = (1.0 / (k_rrf + bm25_rank)) + (1.0 / (k_rrf + vec_rank))
            enriched = dict(item)
            enriched["relevance_score"] = round(rrf_score, 6)
            scored.append((rrf_score, enriched))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:top_k]]
