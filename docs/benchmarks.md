# Benchmarks

This file documents how to reproduce Synapse's performance numbers and what to expect. It intentionally does not hardcode results — numbers from a scaffold that never ran are worse than no numbers at all. Run `make benchmark` against a live deployment and paste the actual output below before sharing this repo.

## How to run

```bash
make dev              # or: make prod, against a deployed stack
make seed              # populate the knowledge base — affects query_knowledge_base results
make benchmark          # runs scripts/benchmark.py
```

`scripts/benchmark.py` sends a fixed set of 8 queries — including 3 deliberately near-duplicate pairs — to `/v1/intelligence/query`, records latency and cache hit/miss for each, and writes a timestamped JSON report to `benchmarks/results/`.

## What's measured

| Metric | How it's computed | Why it matters |
|---|---|---|
| Semantic cache hit rate | `hits / (hits + misses)` from Redis, across the benchmark run | Every cache hit skips the full LangGraph pipeline — this is the direct cost/latency win from ADR-003 |
| p50 / p95 latency | `statistics.median` / 95th percentile over all query latencies | p50 shows typical response time; p95 shows the tail — what a frustrated user actually experiences |
| Per-query cache hit flag | Recorded per query in the JSON report | Lets you verify *which* near-duplicate pairs actually triggered a cache hit at the 0.92 similarity threshold |

## Reading the results file

```json
{
  "timestamp": "...",
  "total_queries": 8,
  "cache_hits": 3,
  "cache_hit_rate_pct": 37.5,
  "latency_p50_ms": 14200.5,
  "latency_p95_ms": 48300.2,
  "results": [ ... per-query breakdown ... ]
}
```

## Interpreting cache hit rate

The benchmark's 8 queries include 3 near-duplicate pairs, so a **well-functioning cache** should land the hit rate somewhere in the 25–40% range on this specific query set — not because that's some universal target, but because that's what 3 duplicate-ish pairs out of 8 total queries structurally caps out at. A hit rate near 0% on this set means the similarity threshold or the embedding step is broken. A hit rate near 100% means the threshold is too loose and unrelated queries are matching.

For a realistic production hit rate estimate, you'd need to benchmark against real user query logs, not this synthetic set — real users repeat and rephrase questions far more than 8 hand-picked queries can demonstrate.

## Per-tool MCP latency

The benchmark script measures end-to-end query latency, not per-tool breakdown. For that level of detail — how long `search_arxiv` took versus `query_knowledge_base` versus the LLM calls themselves — see the LangFuse trace for any individual query (linked from the UI's Traces page). Each MCP tool call is recorded as its own span with a `latency_ms` field, via `trace_mcp_tool_call()` in `agents/src/synapse_agents/observability/langfuse_tracer.py`.

## Known limitations of this benchmark

- 8 queries is enough to sanity-check the pipeline, not enough to make statistically confident latency claims. Real load testing would need concurrent requests and a much larger query set.
- The benchmark runs queries sequentially, not concurrently — it measures single-request latency, not throughput under load.
- Cache hit rate depends heavily on the specific queries chosen; it isn't a property of the system in isolation.
