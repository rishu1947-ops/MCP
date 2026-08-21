"""Tests for the news search tool."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from synapse_mcp.tools.news_search import search_news


@pytest.mark.asyncio
async def test_search_news_no_api_key() -> None:
    with patch("synapse_mcp.tools.news_search.settings") as mock_settings:
        mock_settings.news_api_key = ""
        result = await search_news("AI news")
        assert "not configured" in result.lower()


@pytest.mark.asyncio
async def test_search_news_no_articles() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {"articles": []}
    mock_response.raise_for_status = MagicMock()

    with patch("synapse_mcp.tools.news_search.settings") as mock_settings:
        mock_settings.news_api_key = "fake-key"
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await search_news("nonexistent topic xyz")
            assert "No news articles found" in result


@pytest.mark.asyncio
async def test_search_news_formats_articles() -> None:
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "articles": [
            {
                "title": "AI Breakthrough Announced",
                "source": {"name": "TechNews"},
                "publishedAt": "2026-08-15T10:00:00Z",
                "url": "https://example.com/article",
                "description": "A major AI breakthrough was announced today.",
            }
        ]
    }
    mock_response.raise_for_status = MagicMock()

    with patch("synapse_mcp.tools.news_search.settings") as mock_settings:
        mock_settings.news_api_key = "fake-key"
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            mock_client.get.return_value = mock_response
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await search_news("AI breakthrough")
            assert "AI Breakthrough Announced" in result
            assert "TechNews" in result


@pytest.mark.asyncio
async def test_search_news_handles_http_error() -> None:
    with patch("synapse_mcp.tools.news_search.settings") as mock_settings:
        mock_settings.news_api_key = "fake-key"
        with patch("httpx.AsyncClient") as mock_client_cls:
            mock_client = AsyncMock()
            request = httpx.Request("GET", "https://newsapi.org")
            response = httpx.Response(429, request=request)
            mock_client.get.side_effect = httpx.HTTPStatusError(
                "rate limited", request=request, response=response
            )
            mock_client_cls.return_value.__aenter__.return_value = mock_client

            result = await search_news("test")
            assert "failed" in result.lower()
