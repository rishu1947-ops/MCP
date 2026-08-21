# Synapse — Architecture

## System Overview

Synapse is a production-grade multi-agent intelligence platform. A user submits a research query via the UI; the API gateway streams it to an agent service; the agents coordinate via LangGraph and call tools through a custom MCP server; results are streamed back with full observability.

```
User → UI (Streamlit :8501)
          ↓ HTTP + SSE
       API Gateway (FastAPI :8000)
          ↓ HTTP + SSE
       Agent Service (LangGraph :8002)
          ↓ MCP Protocol (SSE transport)
       MCP Tool Server (:8001)
          ↓               ↓              ↓
       NewsAPI          ArXiv API    ChromaDB (:8003)

       Redis (:6379) ← shared by Agent Service + API Gateway
```

---

## Architectural Decision Records

### ADR-001: MCP over direct function calls

**Decision:** The agent service calls tools through MCP protocol (SSE transport), not by importing tool functions directly.

**Reasoning:** MCP decouples tool implementation from agent logic. The MCP server can be versioned, scaled, or replaced without touching agent code. It also mirrors how Claude Desktop and Cursor consume tools, making the project immediately familiar to engineers at AI-first companies. The cost is one extra network hop (~2-5ms on Docker network) — acceptable for a research workload.

**Rejected alternative:** Packaging tools as a shared Python library. Simpler, but defeats the purpose of demonstrating protocol-level MCP ownership.

---

### ADR-002: SSE transport for MCP, not stdio

**Decision:** MCP server runs on SSE/HTTP transport, not stdio.

**Reasoning:** stdio transport requires spawning the MCP server as a subprocess. That works for single-machine setups (Claude Desktop plugins) but breaks in containerised environments. SSE transport is the correct choice for network deployments.

---

### ADR-003: Redis semantic cache with similarity threshold

**Decision:** Before every LLM call, embed the prompt and check Redis for a cached response with cosine similarity >= 0.92.

**Reasoning:** Near-identical queries share a cached response. At 0.92 threshold, false positive rate is negligible on research queries. Cache hit/miss ratio is logged and visible in the Benchmarks dashboard.

---

### ADR-004: Separate agent service, not inline in the API

**Decision:** LangGraph agents run as a separate service (:8002), not inside the FastAPI process.

**Reasoning:** Agent runs take 30-120 seconds. Running them in the API process blocks uvicorn workers. Separation allows independent scaling and gives the API a clean contract.

---

### ADR-005: Four-agent supervisor pattern over chain

**Decision:** LangGraph supervisor routes between Researcher, Analyst, Synthesizer, and Critic agents.

**Reasoning:** A linear chain cannot loop. The supervisor pattern lets the Critic agent send work back to Researcher if it finds gaps, producing a self-correcting loop.

---

## Service Contracts

| Service       | Port | Protocol    | Auth                      |
|---------------|------|-------------|---------------------------|
| UI            | 8501 | HTTP        | none (internal)           |
| API Gateway   | 8000 | HTTP + SSE  | X-API-Key header          |
| Agent Service | 8002 | HTTP + SSE  | service-to-service only   |
| MCP Server    | 8001 | MCP/SSE     | service-to-service only   |
| Redis         | 6379 | Redis       | none (internal network)   |
| ChromaDB      | 8003 | HTTP        | none (internal)           |

---

## Key Metrics to Track

- **Semantic cache hit rate** — target >25% on repeated query domains
- **p50 / p95 agent latency** — target p50 < 15s, p95 < 60s
- **MCP tool call latency per tool** — broken down in LangFuse traces
- **Token cost per query** — tracked via LangFuse
