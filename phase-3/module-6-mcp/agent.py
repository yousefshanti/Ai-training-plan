"""LangChain agent (Gemini) that gets all of its tools from the MCP server.

Run: python agent.py "What is the weather in Ramallah, and the bitcoin price in ILS?"
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")

SERVER = {"apis": {"transport": "stdio", "command": sys.executable, "args": [str(HERE / "server.py")],
                   "env": dict(os.environ)}}

SYSTEM_PROMPT = """You answer questions with live data from external APIs.
- Every fact comes from a tool result. Never answer live data from memory.
- Never do arithmetic yourself. To convert a price, first get it, then pass it as the amount to get_exchange_rate.
- Prefer the specific tool of an API; use query_api when no specific tool fits.
- For a question that needs several APIs, call all of them, then combine the results.
- If a tool returns an error, follow its hint. If the data stays unavailable, say so plainly.
- Name the source of each number. Keep the answer short.

API catalog, read from the MCP server:
"""


async def ask(question: str) -> dict:
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("GOOGLE_API_KEY is not set. Add it to .env (see .env.example).")
    llm = init_chat_model(os.getenv("LLM_MODEL", "gemini-3.5-flash-lite"), model_provider="google_genai", max_retries=4)
    async with MultiServerMCPClient(SERVER).session("apis") as session:
        tools = await load_mcp_tools(session)
        catalog = (await session.read_resource("apis://catalog")).contents[0].text
        agent = create_agent(llm, tools, system_prompt=SYSTEM_PROMPT + catalog)
        result = await agent.ainvoke({"messages": [("user", question)]}, {"recursion_limit": 25})
    messages = result["messages"]
    calls = [f"{c['name']}({c['args']})" for m in messages for c in getattr(m, "tool_calls", [])]
    return {"answer": messages[-1].text, "tool_calls": calls}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python agent.py "your question"')
    out = asyncio.run(ask(" ".join(sys.argv[1:])))
    print("tools:", *out["tool_calls"], sep="\n  ")
    print("\n" + out["answer"])
