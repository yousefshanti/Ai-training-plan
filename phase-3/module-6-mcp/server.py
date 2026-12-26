"""MCP server that exposes the external APIs.

Metadata endpoints (resources): apis://catalog and apis://{name}/metadata
Query endpoint (tool):          query_api(api, params)
Plus one tool per API, converted from the LangChain tools.

Run: python server.py   (stdio transport; an MCP client normally starts it)
"""
from __future__ import annotations

import json
from pathlib import Path

from dotenv import load_dotenv
from langchain_mcp_adapters.tools import to_fastmcp
from mcp.server.fastmcp import FastMCP
from pydantic import ValidationError

from tools import APIS, metadata

load_dotenv(Path(__file__).parent / ".env")

mcp = FastMCP("external-apis", tools=[to_fastmcp(api["tool"]) for api in APIS.values()], log_level="WARNING")


@mcp.resource("apis://catalog", mime_type="application/json")
def catalog() -> str:
    """Every available API with its description, parameters and an example."""
    return json.dumps([metadata(name) for name in APIS])


@mcp.resource("apis://{name}/metadata", mime_type="application/json")
def api_metadata(name: str) -> str:
    """Metadata of one API."""
    if name not in APIS:
        raise ValueError(f"Unknown API '{name}'. Available: {', '.join(APIS)}")
    return json.dumps(metadata(name))


@mcp.tool()
def query_api(api: str, params: dict) -> dict:
    """Query any API from the catalog by name, with its parameters as an object.

    Example: api="weather", params={"city": "Ramallah"}
    """
    if api not in APIS:
        return {"error": f"Unknown API '{api}'.", "hint": f"Use one of: {', '.join(APIS)}."}
    try:
        return APIS[api]["tool"].invoke(params)
    except ValidationError:
        return {"error": f"Invalid parameters for '{api}'.", "hint": f"Example: {json.dumps(APIS[api]['example'])}"}


if __name__ == "__main__":
    mcp.run()
