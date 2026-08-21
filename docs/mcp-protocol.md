# Why MCP?

This document is the answer to the question every interviewer asks: *"why did you use MCP instead of just calling your tool functions directly?"*

## What MCP actually is

The Model Context Protocol is a JSON-RPC-based standard for connecting an AI application (the "client" — here, the LangGraph agent service) to a separate process or service that exposes tools, resources, and prompts (the "server" — here, the Synapse MCP server). Anthropic maintains the spec and the reference Python SDK.

The key architectural idea: **the client never imports the server's code.** It discovers tools at runtime via `list_tools()`, and invokes them via `call_tool(name, args)` over whatever transport is configured. The agent has no compile-time dependency on how a tool is implemented — only on its name, its JSON schema, and its natural-language description.

## What we built

Synapse implements a real MCP server, not just a client. That distinction matters: most portfolio projects consume an existing MCP server (e.g. a filesystem or Slack connector). Building the server side means:

- Defining tool schemas (in our case, auto-derived from Python type hints and docstrings via the `@server.tool()` decorator in the `mcp` SDK's high-level `MCPServer` class)
- Handling the SSE transport lifecycle (`/sse` for the event stream, `/messages/` for client-to-server calls)
- Making tool execution failures safe — every tool in `mcp_server/src/synapse_mcp/tools/` catches its own exceptions and returns an error string rather than raising, so a broken external API (say, NewsAPI down) degrades one tool's output instead of crashing the protocol session

## Why SSE transport, not stdio

The MCP spec supports two transports out of the box:

- **stdio** — the client spawns the server as a subprocess and talks over stdin/stdout. This is what Claude Desktop uses for local plugins: client and server are always on the same machine, in a parent-child process relationship.
- **SSE (Server-Sent Events over HTTP)** — the client and server are independent network services, connected over a normal HTTP connection.

Synapse runs the MCP server and the agent service as *separate Docker containers*. There's no parent-child process relationship, and no shared filesystem assumption. stdio simply doesn't fit that topology — you can't spawn a subprocess in a different container. SSE is the only correct choice for our deployment shape, and it also means the MCP server can be scaled, redeployed, or replaced independently of the agent service, which is the point of the decoupling in the first place.

## Why this over just calling functions directly

The honest tradeoff: direct function calls would be faster (no network hop, no serialization) and simpler to write. We chose MCP anyway because:

1. **It's the emerging standard.** Claude Desktop, Cursor, and a growing set of IDE integrations all speak MCP. Building the server side means the skill transfers directly — the same server could be plugged into any MCP-compatible client with zero changes.
2. **It forces a clean interface boundary.** Because the agent can only interact with tools through the protocol, tool implementation details (which vector DB, which HTTP client, which retry policy) can't leak into agent logic. That's a real production discipline, not just a resume line.
3. **It's independently testable and deployable.** `mcp_server/` has its own test suite, its own Dockerfile, and its own health check — it can be redeployed without touching the agent service.

The cost is a network hop per tool call (~2–5ms on the Docker bridge network in local testing) — negligible next to LLM inference latency, which dominates end-to-end response time by two to three orders of magnitude.

## Where the schema comes from

Older MCP SDK versions required hand-authoring JSON Schema for every tool. The version we built against (`mcp` v2.0's `MCPServer`) derives the schema automatically from the Python function signature and docstring:

```python
@server.tool()
async def search_arxiv(query: str, max_results: int = 8) -> str:
    """Search ArXiv for research papers matching the query."""
    ...
```

This becomes a tool named `search_arxiv`, described by the docstring, with `query` required and `max_results` optional with a default — all without writing a schema by hand. It's a meaningful ergonomic improvement over the low-level `Server` API, and it's worth knowing both exist, since a lot of MCP code and tutorials online still target the older pattern.
