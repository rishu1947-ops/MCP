"""
Post-deploy smoke test — verifies all services are up and the full
pipeline works end-to-end. Exits non-zero on failure (CI-friendly).

Usage: make smoke   (or: python scripts/smoke_test.py)
"""
from __future__ import annotations

import json
import os
import sys
import time

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "synapse-dev-key-change-in-prod")
HEADERS = {"X-API-Key": API_KEY}


def check(name: str, fn) -> bool:
    print(f"  {name}...", end=" ", flush=True)
    try:
        fn()
        print("✅")
        return True
    except AssertionError as e:
        print(f"❌ {e}")
        return False
    except Exception as e:
        print(f"❌ {type(e).__name__}: {e}")
        return False


def test_health() -> None:
    resp = httpx.get(f"{API_BASE_URL}/health", headers=HEADERS, timeout=10.0)
    assert resp.status_code == 200, f"status={resp.status_code}"
    data = resp.json()
    assert data.get("status") in ("ok", "degraded"), f"unexpected status: {data}"


def test_auth_required() -> None:
    resp = httpx.post(
        f"{API_BASE_URL}/v1/intelligence/query",
        json={"query": "test"},
        timeout=10.0,
    )
    assert resp.status_code == 401, f"expected 401, got {resp.status_code}"


def test_end_to_end_query() -> None:
    events_seen = []
    got_response = False

    with httpx.stream(
        "POST",
        f"{API_BASE_URL}/v1/intelligence/query",
        json={"query": "What is the Model Context Protocol?", "max_sources": 5},
        headers=HEADERS,
        timeout=180.0,
    ) as response:
        assert response.status_code == 200, f"status={response.status_code}"

        for line in response.iter_lines():
            if not line or not line.startswith("data:"):
                continue
            data = json.loads(line[len("data:") :].strip())
            events_seen.append(data.get("event_type"))

            if data.get("event_type") == "response":
                content = data.get("content", {})
                assert content.get("report"), "empty report in response event"
                got_response = True

    assert got_response, f"never received a 'response' event. Events seen: {events_seen}"


def main() -> int:
    print(f"Running smoke tests against {API_BASE_URL}\n")

    results = [
        check("Health endpoint", test_health),
        check("Auth enforcement (401 without key)", test_auth_required),
        check("End-to-end query pipeline", test_end_to_end_query),
    ]

    passed = sum(results)
    total = len(results)
    print(f"\n{passed}/{total} checks passed")

    if passed < total:
        print("SMOKE TEST FAILED")
        return 1

    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
