"""
Seed ChromaDB with sample knowledge base documents.
Run inside the mcp-server container: make seed
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "mcp_server" / "src"))

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

CHROMA_HOST = "chromadb"
CHROMA_PORT = 8000
COLLECTION_NAME = "synapse_knowledge_base"
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

SAMPLE_DOCS = [
    {
        "id": "doc_001",
        "title": "Model Context Protocol Overview",
        "source": "internal",
        "text": (
            "The Model Context Protocol (MCP) is an open standard for connecting AI "
            "assistants to external tools and data sources. It defines a client-server "
            "architecture where servers expose tools, resources, and prompts through a "
            "standardized JSON-RPC interface. MCP supports multiple transports including "
            "stdio for local subprocess communication and SSE for networked deployments. "
            "Major AI applications including Claude Desktop, Cursor, and various IDE "
            "integrations use MCP to give language models access to real-time data and "
            "actions beyond their training corpus."
        ),
    },
    {
        "id": "doc_002",
        "title": "LangGraph Multi-Agent Patterns",
        "source": "internal",
        "text": (
            "LangGraph supports several multi-agent orchestration patterns. The supervisor "
            "pattern uses a central routing node that decides which specialist agent handles "
            "each step, enabling dynamic and conditional workflows. This differs from simple "
            "sequential chains because the supervisor can loop back to earlier agents based on "
            "intermediate results. A common production pattern adds a critic node after "
            "synthesis to enable self-correction loops, where output quality is evaluated "
            "before being returned to the user."
        ),
    },
    {
        "id": "doc_003",
        "title": "Semantic Caching for LLM Applications",
        "source": "internal",
        "text": (
            "Semantic caching reduces LLM API costs and latency by storing responses keyed "
            "by embedding similarity rather than exact string match. When a new query arrives, "
            "its embedding is compared against cached query embeddings using cosine similarity. "
            "If a sufficiently similar past query exists above a threshold (commonly 0.90-0.95), "
            "the cached response is returned instead of calling the LLM. This is particularly "
            "effective for research and support applications where users frequently ask "
            "semantically equivalent questions with different phrasing."
        ),
    },
    {
        "id": "doc_004",
        "title": "Redis as Agent Working Memory",
        "source": "internal",
        "text": (
            "Redis is commonly used to provide short-term working memory for conversational "
            "AI agents. A sliding-window approach stores the last N messages per session as a "
            "Redis list, trimmed on each write to bound memory usage. TTL expiration ensures "
            "abandoned sessions don't accumulate indefinitely. This pattern gives agents "
            "context continuity across multiple turns without requiring a full database, and "
            "scales horizontally since Redis operations are O(1) for list push/trim."
        ),
    },
    {
        "id": "doc_005",
        "title": "Production Observability for LLM Agents",
        "source": "internal",
        "text": (
            "Production LLM agent systems require observability beyond standard application "
            "logging. Tools like LangFuse capture structured traces of every LLM call, tool "
            "invocation, and chain step, including token usage, latency, and cost per "
            "operation. This enables debugging of multi-step agent failures, identification "
            "of expensive or slow tool calls, and cost attribution per user or session. "
            "Trace-level observability is considered a baseline requirement for any agentic "
            "system deployed beyond a prototype stage."
        ),
    },
]


def main() -> None:
    print(f"Connecting to ChromaDB at {CHROMA_HOST}:{CHROMA_PORT}...")
    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)

    embed_fn = SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )

    existing = collection.count()
    print(f"Collection currently has {existing} documents.")

    collection.upsert(
        ids=[d["id"] for d in SAMPLE_DOCS],
        documents=[d["text"] for d in SAMPLE_DOCS],
        metadatas=[{"title": d["title"], "source": d["source"]} for d in SAMPLE_DOCS],
    )

    print(f"✅ Seeded {len(SAMPLE_DOCS)} documents. Collection now has {collection.count()} total.")


if __name__ == "__main__":
    main()
