"""ArXiv paper search tool — no API key required."""
from __future__ import annotations

import asyncio
from datetime import datetime

import arxiv
import structlog

logger = structlog.get_logger(__name__)


async def search_arxiv(query: str, max_results: int = 8) -> str:
    """
    Search ArXiv for research papers matching the query.
    Returns a formatted list of papers with title, authors, abstract, and URL.

    Args:
        query: Search terms (e.g. 'transformer attention mechanisms NLP')
        max_results: Number of papers to return (1-20)
    """
    max_results = min(max(1, max_results), 20)
    logger.info("arxiv_search", query=query, max_results=max_results)

    try:
        client = arxiv.Client(page_size=max_results, num_retries=3)
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.Relevance,
        )

        results = await asyncio.to_thread(lambda: list(client.results(search)))

        if not results:
            return f"No ArXiv papers found for query: '{query}'"

        papers = []
        for paper in results:
            authors = ", ".join(a.name for a in paper.authors[:3])
            if len(paper.authors) > 3:
                authors += f" et al."
            published = paper.published.strftime("%Y-%m-%d") if paper.published else "unknown"
            papers.append(
                f"**{paper.title}**\n"
                f"Authors: {authors}\n"
                f"Published: {published}\n"
                f"URL: {paper.entry_id}\n"
                f"Abstract: {paper.summary[:400].strip()}...\n"
            )

        return f"Found {len(papers)} ArXiv papers for '{query}':\n\n" + "\n---\n".join(papers)

    except Exception as e:
        logger.error("arxiv_search_error", query=query, error=str(e))
        return f"ArXiv search failed: {e}"
