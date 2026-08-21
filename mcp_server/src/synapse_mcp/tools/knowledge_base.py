"""ChromaDB knowledge base tool — hybrid BM25 + vector retrieval."""
from __future__ import annotations

import asyncio
from functools import lru_cache

import chromadb
import structlog
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from rank_bm25 import BM25Okapi

from synapse_mcp.config import settings

logger = structlog.get_logger(__name__)


@lru_cache(maxsize=1)
def _get_chroma_client() -> chromadb.HttpClient:
    return chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)


@lru_cache(maxsize=1)
def _get_embed_fn() -> SentenceTransformerEmbeddingFunction:
    return SentenceTransformerEmbeddingFunction(model_name=settings.embed_model)


def _get_collection() -> chromadb.Collection:
    client = _get_chroma_client()
    return client.get_or_create_collection(
        name=settings.chroma_collection_name,
        embedding_function=_get_embed_fn(),
        metadata={"hnsw:space": "cosine"},
    )


async def query_knowledge_base(query: str, n_results: int = 6) -> str:
    """
    Retrieve relevant documents from the Synapse knowledge base using
    hybrid search (vector similarity + BM25 keyword ranking).
    Results are re-ranked by combined score.

    Args:
        query: Natural language query to search for
        n_results: Number of results to return (1-20)
    """
    n_results = min(max(1, n_results), 20)
    logger.info("kb_query", query=query, n_results=n_results)

    try:
        collection = await asyncio.to_thread(_get_collection)
        count = await asyncio.to_thread(collection.count)

        if count == 0:
            return (
                "Knowledge base is empty. Run 'make seed' to populate it with documents."
            )

        # Vector search — fetch 3× results for BM25 re-ranking
        fetch_n = min(n_results * 3, count)
        vector_results = await asyncio.to_thread(
            collection.query,
            query_texts=[query],
            n_results=fetch_n,
            include=["documents", "metadatas", "distances"],
        )

        docs = vector_results["documents"][0]
        metas = vector_results["metadatas"][0]
        distances = vector_results["distances"][0]

        if not docs:
            return f"No documents found for: '{query}'"

        # BM25 re-ranking on top of vector results
        tokenized = [d.lower().split() for d in docs]
        bm25 = BM25Okapi(tokenized)
        bm25_scores = bm25.get_scores(query.lower().split())

        # Normalize and combine scores (vector similarity + BM25)
        max_bm25 = max(bm25_scores) if max(bm25_scores) > 0 else 1.0
        combined = [
            (i, (1 - dist) * 0.6 + (bm25_scores[i] / max_bm25) * 0.4)
            for i, dist in enumerate(distances)
        ]
        combined.sort(key=lambda x: x[1], reverse=True)
        top_indices = [i for i, _ in combined[:n_results]]

        results = []
        for rank, idx in enumerate(top_indices):
            meta = metas[idx] or {}
            score = combined[rank][1]
            results.append(
                f"[{rank + 1}] **{meta.get('title', 'Document')}**\n"
                f"Source: {meta.get('source', 'unknown')} | Score: {score:.3f}\n"
                f"{docs[idx][:500].strip()}\n"
            )

        return (
            f"Found {len(results)} relevant documents for '{query}':\n\n"
            + "\n---\n".join(results)
        )

    except Exception as e:
        logger.error("kb_query_error", query=query, error=str(e))
        return f"Knowledge base query failed: {e}"
