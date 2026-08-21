"""News search tool via NewsAPI."""
from __future__ import annotations

import httpx
import structlog

from synapse_mcp.config import settings

logger = structlog.get_logger(__name__)

NEWSAPI_BASE = "https://newsapi.org/v2/everything"


async def search_news(query: str, max_results: int = 8, days_back: int = 7) -> str:
    """
    Search recent news articles about a topic.

    Args:
        query: Search terms (e.g. 'NVIDIA AI chips market')
        max_results: Number of articles to return (1-20)
        days_back: How many days back to search (1-30)
    """
    if not settings.news_api_key:
        return "NewsAPI key not configured. Set NEWS_API_KEY in .env"

    max_results = min(max(1, max_results), 20)
    days_back = min(max(1, days_back), 30)

    from datetime import datetime, timedelta
    from_date = (datetime.utcnow() - timedelta(days=days_back)).strftime("%Y-%m-%d")

    logger.info("news_search", query=query, max_results=max_results)

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                NEWSAPI_BASE,
                params={
                    "q": query,
                    "from": from_date,
                    "sortBy": "relevancy",
                    "pageSize": max_results,
                    "language": "en",
                    "apiKey": settings.news_api_key,
                },
            )
            response.raise_for_status()
            data = response.json()

        articles = data.get("articles", [])
        if not articles:
            return f"No news articles found for: '{query}'"

        formatted = []
        for a in articles:
            formatted.append(
                f"**{a.get('title', 'No title')}**\n"
                f"Source: {a.get('source', {}).get('name', 'Unknown')}\n"
                f"Published: {a.get('publishedAt', 'unknown')[:10]}\n"
                f"URL: {a.get('url', '')}\n"
                f"Summary: {(a.get('description') or '')[:300].strip()}\n"
            )

        return (
            f"Found {len(formatted)} news articles for '{query}' "
            f"(last {days_back} days):\n\n" + "\n---\n".join(formatted)
        )

    except httpx.HTTPStatusError as e:
        logger.error("news_api_http_error", status=e.response.status_code, error=str(e))
        return f"NewsAPI request failed (HTTP {e.response.status_code})"
    except Exception as e:
        logger.error("news_search_error", query=query, error=str(e))
        return f"News search failed: {e}"
