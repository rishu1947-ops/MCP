"""
Synapse MCP Server — Custom tool server using the MCP protocol (SSE transport).

Built against `mcp` SDK v2.0's high-level `MCPServer` API, which auto-derives
tool schemas from function type hints and docstrings via the `@server.tool()`
decorator — no manual JSON schema authoring required.

Architecture note (ADR-002): We use SSE transport (not stdio) so the server
can run as an independent Docker service reachable over the container network,
rather than being spawned as a subprocess of the client.
"""
from __future__ import annotations

import structlog
import uvicorn
from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware


from synapse_mcp.config import settings
from synapse_mcp.tools.arxiv_search import search_arxiv
from synapse_mcp.tools.data_analysis import analyze_data
from synapse_mcp.tools.knowledge_base import query_knowledge_base
from synapse_mcp.tools.news_search import search_news
from synapse_mcp.tools.web_scrape import scrape_url

logger = structlog.get_logger(__name__)

# ── MCP Server ─────────────────────────────────────────────────────────────

server: MCPServer = MCPServer(name="synapse-mcp", version="0.1.0")

# Register each tool. Schema is auto-derived from type hints; description
# comes from the function's docstring. Each underlying implementation already
# catches its own exceptions and returns an error string rather than raising,
# so tool failures surface as normal text content, not protocol-level errors.
search_arxiv = server.tool()(search_arxiv)
search_news = server.tool()(search_news)
scrape_url = server.tool()(scrape_url)
query_knowledge_base = server.tool()(query_knowledge_base)
analyze_data = server.tool()(analyze_data)

REGISTERED_TOOL_NAMES = [
    "search_arxiv",
    "search_news",
    "scrape_url",
    "query_knowledge_base",
    "analyze_data",
]


@server.custom_route("/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "status": "ok",
            "service": "synapse-mcp",
            "tools": len(REGISTERED_TOOL_NAMES),
        }
    )


# Build the final Starlette app: MCP's SSE routes (/sse, /messages/) plus
# our custom /health route registered above.

app = server.sse_app(sse_path="/sse", message_path="/messages/")

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "mcp-server"],
)


if __name__ == "__main__":
    from synapse_shared.logging import setup_logging

    setup_logging(level=settings.log_level, fmt=settings.log_format)
    logger.info(
        "mcp_server_starting",
        host=settings.host,
        port=settings.port,
        tools=REGISTERED_TOOL_NAMES,
    )
    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None)
