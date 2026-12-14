# Synapse — AI Research Intelligence Platform

> Multi-agent intelligence platform with a custom MCP tool server, LangGraph orchestration, Redis semantic caching, and full LangFuse observability.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/protocol-MCP-black)
![LangGraph](https://img.shields.io/badge/agents-LangGraph-orange)
![Docker](https://img.shields.io/badge/deploy-Docker%20Compose-2496ED?logo=docker&logoColor=white)

## What it does

Ask a research question ("How are rising rates affecting regional bank margins?") and Synapse runs a team of agents over a **custom MCP tool server**:

- **Supervisor** plans the work and routes between agents.
- **Researcher** calls MCP tools for news, arXiv papers, web pages and the internal knowledge base.
- **Analyst** runs quantitative analysis on the gathered data.
- **Synthesizer** writes the report; **Critic** checks it and sends it back if claims are unsupported.

Results stream to the UI over SSE. Near-duplicate questions are answered from a **Redis semantic cache** (cosine threshold 0.92), and every tool call, token count and latency is traced in **Langfuse**.

## Highlights

- Custom MCP server with 5 tools (NewsAPI, arXiv, web scraper, ChromaDB knowledge base, XGBoost data analysis) over SSE transport
- LangGraph multi-agent graph: supervisor, researcher, analyst, synthesizer, critic
- Redis semantic cache served ~20% of benchmark queries without re-running the agent graph
- FastAPI gateway with auth, rate limiting, request IDs and SSE streaming
- 55 tests across the MCP server, agents and API; GitHub Actions workflow for ruff, mypy and pytest
- 6 services wired with Docker Compose

---

## Architecture

```
UI (Streamlit) → API Gateway (FastAPI) → Agent Service (LangGraph)
                                                ↓
                                      MCP Tool Server (custom)
                                      ├── NewsAPI search
                                      ├── ArXiv paper search
                                      ├── Web scraper
                                      ├── ChromaDB knowledge base
                                      └── Data analysis (XGBoost)

Redis → semantic cache + agent working memory
LangFuse → traces, token cost, per-tool latency
```

See [docs/architecture.md](docs/architecture.md) for full ADRs.

---

## Quick Start

```bash
git clone https://github.com/rishu1947-ops/MCP.git synapse
cd synapse
cp .env.example .env          # fill in API keys
make dev                      # starts all 6 services
```

Open http://localhost:8501 for the UI, http://localhost:8000/docs for the API.

---

## Services

| Service | Port | Description |
|---|---|---|
| UI | 8501 | Streamlit dashboard — chat, traces, benchmarks |
| API | 8000 | FastAPI gateway with SSE streaming |
| Agents | 8002 | LangGraph multi-agent orchestration |
| MCP Server | 8001 | Custom MCP tool server (SSE transport) |
| Redis | 6379 | Semantic cache + agent memory |
| ChromaDB | 8003 | Vector knowledge base |

---

## Commands

```bash
make dev          # start all services with hot reload
make test         # run all tests
make lint         # ruff check
make typecheck    # mypy strict
make benchmark    # measure cache hit rate + p95 latency
make seed         # seed ChromaDB knowledge base
make smoke        # post-deploy smoke test
```

---

## Benchmarks

After seeding and running queries, `make benchmark` reports:

- Semantic cache hit rate
- p50 / p95 agent query latency
- Per-tool MCP call latency
- Token cost per query (via LangFuse)

Results saved to `benchmarks/results/`.

---

## Stack

`mcp` · `langgraph` · `langchain-anthropic` · `langfuse` · `redis` · `fastapi` · `chromadb` · `sentence-transformers` · `xgboost` · `streamlit` · `docker`
