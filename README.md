# Synapse — AI Research Intelligence Platform

> Multi-agent intelligence platform with a custom MCP tool server, LangGraph orchestration, Redis semantic caching, and full LangFuse observability.

[![CI](https://github.com/your-username/synapse/actions/workflows/ci.yml/badge.svg)](https://github.com/your-username/synapse/actions)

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
git clone https://github.com/your-username/synapse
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
