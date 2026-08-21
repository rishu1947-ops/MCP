"""Tests for the ArXiv search tool."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from synapse_mcp.tools.arxiv_search import search_arxiv


@pytest.mark.asyncio
async def test_search_arxiv_no_results() -> None:
    with patch("synapse_mcp.tools.arxiv_search.arxiv.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.results.return_value = iter([])
        mock_client_cls.return_value = mock_client

        result = await search_arxiv("nonexistent topic xyz123", max_results=5)
        assert "No ArXiv papers found" in result


@pytest.mark.asyncio
async def test_search_arxiv_formats_results() -> None:
    mock_paper = MagicMock()
    mock_paper.title = "Attention Is All You Need"
    mock_paper.authors = [MagicMock(name="Vaswani")]
    mock_paper.summary = "A" * 500
    mock_paper.entry_id = "https://arxiv.org/abs/1706.03762"
    mock_paper.published = None

    with patch("synapse_mcp.tools.arxiv_search.arxiv.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.results.return_value = iter([mock_paper])
        mock_client_cls.return_value = mock_client

        result = await search_arxiv("transformers", max_results=1)
        assert "Attention Is All You Need" in result
        assert "arxiv.org" in result


@pytest.mark.asyncio
async def test_search_arxiv_max_results_clamped() -> None:
    """max_results should be clamped to [1, 20] regardless of input."""
    with patch("synapse_mcp.tools.arxiv_search.arxiv.Search") as mock_search_cls:
        with patch("synapse_mcp.tools.arxiv_search.arxiv.Client") as mock_client_cls:
            mock_client = MagicMock()
            mock_client.results.return_value = iter([])
            mock_client_cls.return_value = mock_client

            await search_arxiv("test", max_results=999)
            _, kwargs = mock_search_cls.call_args
            assert kwargs["max_results"] == 20


@pytest.mark.asyncio
async def test_search_arxiv_handles_exception() -> None:
    with patch("synapse_mcp.tools.arxiv_search.arxiv.Client") as mock_client_cls:
        mock_client_cls.side_effect = RuntimeError("network error")
        result = await search_arxiv("test query")
        assert "failed" in result.lower()
