"""
Benchmark script — measures p50/p95 latency and semantic cache hit rate.

Runs a fixed set of queries (with intentional near-duplicates to exercise
the semantic cache), records latency per query, and writes a JSON report
to benchmarks/results/.

Usage: make benchmark   (or: python scripts/benchmark.py)
"""
from __future__ import annotations

import json
import os
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "synapse-dev-key-change-in-prod")
HEADERS = {"X-API-Key": API_KEY}

RESULTS_DIR = Path(__file__).parent.parent / "benchmarks" / "results"

# Deliberately includes near-duplicate phrasings to exercise the semantic cache
QUERIES = [
    "What are the latest developments in AI agent orchestration frameworks?",
    "Recent developments in AI agent orchestration frameworks",  # near-dup of #1
    "How does the Model Context Protocol work?",
    "Explain how MCP (Model Context Protocol) functions",  # near-dup of #3
    "What is semantic caching and how does it reduce LLM costs?",
    "Latest research on transformer attention mechanisms",
    "Current state of retrieval-augmented generation techniques",
    "Recent research on transformer attention mechanisms",  # near-dup of #6
]


def run_query(query: str) -> dict:
    start = time.monotonic()
    session_id = None
    cache_hit = False
    error = None
    report_len = 0

    try:
        with httpx.stream(
            "POST",
            f"{API_BASE_URL}/v1/intelligence/query",
            json={"query": query, "session_id": session_id, "max_sources": 10},
            headers=HEADERS,
            timeout=180.0,
        ) as response:
            for line in response.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = json.loads(line[len("data:") :].strip())
                content = data.get("content", {})
                if data.get("event_type") == "response":
                    cache_hit = content.get("cache_hit", False)
                    report_len = len(content.get("report", ""))
                if data.get("event_type") == "error":
                    error = content.get("error")

    except Exception as e:
        error = str(e)

    latency_ms = (time.monotonic() - start) * 1000
    return {
        "query": query,
        "latency_ms": round(latency_ms, 2),
        "cache_hit": cache_hit,
        "report_len": report_len,
        "error": error,
    }


def main() -> None:
    print(f"Running {len(QUERIES)} benchmark queries against {API_BASE_URL}...\n")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    for i, query in enumerate(QUERIES, 1):
        print(f"[{i}/{len(QUERIES)}] {query[:60]}...")
        result = run_query(query)
        results.append(result)
        status = "⚡ CACHE HIT" if result["cache_hit"] else "🔄 fresh"
        err = f" ERROR: {result['error']}" if result["error"] else ""
        print(f"    {status} · {result['latency_ms']:.0f}ms{err}\n")

    latencies = [r["latency_ms"] for r in results if not r["error"]]
    cache_hits = sum(1 for r in results if r["cache_hit"])
    errors = sum(1 for r in results if r["error"])

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_queries": len(results),
        "errors": errors,
        "cache_hits": cache_hits,
        "cache_hit_rate_pct": round(cache_hits / len(results) * 100, 1),
        "latency_p50_ms": round(statistics.median(latencies), 2) if latencies else None,
        "latency_p95_ms": (
            round(statistics.quantiles(latencies, n=20)[18], 2)
            if len(latencies) >= 5
            else (max(latencies) if latencies else None)
        ),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "results": results,
    }

    out_path = RESULTS_DIR / f"benchmark_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    out_path.write_text(json.dumps(summary, indent=2))

    print("=" * 60)
    print("BENCHMARK SUMMARY")
    print("=" * 60)
    print(f"Total queries:     {summary['total_queries']}")
    print(f"Errors:            {summary['errors']}")
    print(f"Cache hit rate:    {summary['cache_hit_rate_pct']}%")
    print(f"Latency p50:       {summary['latency_p50_ms']}ms")
    print(f"Latency p95:       {summary['latency_p95_ms']}ms")
    print(f"Latency mean:      {summary['latency_mean_ms']}ms")
    print(f"\nFull report saved: {out_path}")


if __name__ == "__main__":
    main()
