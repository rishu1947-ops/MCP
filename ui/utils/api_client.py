"""HTTP client for talking to the Synapse API gateway."""
from __future__ import annotations

import json
import os

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
API_KEY = os.getenv("API_KEY", "synapse-dev-key-change-in-prod")

HEADERS = {"X-API-Key": API_KEY}


def stream_query(query: str, session_id: str | None, max_sources: int = 10):
    """
    Generator yielding parsed SSE event dicts from the intelligence query endpoint.
    Usage: for event in stream_query(...): ...
    """
    payload = {"query": query, "session_id": session_id, "max_sources": max_sources}

    with httpx.stream(
        "POST",
        f"{API_BASE_URL}/v1/intelligence/query",
        json=payload,
        headers=HEADERS,
        timeout=180.0,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line or not line.startswith("data:"):
                continue
            raw = line[len("data:") :].strip()
            try:
                yield json.loads(raw)
            except json.JSONDecodeError:
                continue


def get_health() -> dict:
    try:
        resp = httpx.get(f"{API_BASE_URL}/health", headers=HEADERS, timeout=5.0)
        return resp.json()
    except Exception as e:
        return {"status": "unreachable", "error": str(e)}


def get_stats() -> dict:
    try:
        resp = httpx.get(f"{API_BASE_URL}/stats", headers=HEADERS, timeout=5.0)
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


def clear_session(session_id: str) -> dict:
    try:
        resp = httpx.delete(f"{API_BASE_URL}/v1/sessions/{session_id}", headers=HEADERS, timeout=5.0)
        return resp.json()
    except Exception as e:
        return {"error": str(e)}
