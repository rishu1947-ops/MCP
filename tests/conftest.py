"""
Root-level integration test fixtures.
These tests require the full docker-compose stack running.
Run with: pytest tests/ -m integration
"""
from __future__ import annotations

import os

import pytest

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")


def pytest_configure(config):
    config.addinivalue_line("markers", "integration: requires live docker-compose stack")
