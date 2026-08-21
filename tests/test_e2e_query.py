"""
End-to-end integration test — requires the full stack running via
docker compose. Skipped automatically if the API is unreachable.
"""
from __future__ import annotations

import json
import os

import httpx
import pytest

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "synapse-dev-key-change-in-prod")
HEADERS = {"X-API-Key": API_KEY}


def _stack_is_up() -> bool:
    try:
        resp = httpx.get(f"{API_BASE_URL}/health", timeout=3.0)
        return resp.status_code == 200
    except Exception:
        return False


pytestmark = pytest.mark.integration
requires_stack = pytest.mark.skipif(
    not _stack_is_up(), reason="Full docker-compose stack is not running"
)


@requires_stack
def test_full_pipeline_returns_report() -> None:
    events = []
    report = None

    with httpx.stream(
        "POST",
        f"{API_BASE_URL}/v1/intelligence/query",
        json={"query": "What is the Model Context Protocol?", "max_sources": 5},
        headers=HEADERS,
        timeout=180.0,
    ) as response:
        assert response.status_code == 200
        for line in response.iter_lines():
            if not line or not line.startswith("data:"):
                continue
            data = json.loads(line[len("data:") :].strip())
            events.append(data.get("event_type"))
            if data.get("event_type") == "response":
                report = data.get("content", {}).get("report")

    assert "agent_handoff" in events
    assert report is not None
    assert len(report) > 100


@requires_stack
def test_repeated_query_hits_cache() -> None:
    query = "Explain the Model Context Protocol architecture"

    def run(q: str) -> bool:
        with httpx.stream(
            "POST",
            f"{API_BASE_URL}/v1/intelligence/query",
            json={"query": q, "max_sources": 5},
            headers=HEADERS,
            timeout=180.0,
        ) as response:
            for line in response.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = json.loads(line[len("data:") :].strip())
                if data.get("event_type") == "response":
                    return data.get("content", {}).get("cache_hit", False)
        return False

    run(query)              # first call — populates cache
    second_hit = run(query)  # second call — should hit cache
    assert second_hit is True
