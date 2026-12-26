# External APIs MCP Server

Phase 3 · Module 6 (Model Context Protocol). An MCP server that exposes external APIs to an AI agent, with metadata about each API and one endpoint for dynamic queries. A LangChain agent (Gemini) gets all of its tools from this server.

| API | Provider | Key |
|---|---|---|
| `weather` | OpenWeatherMap, or Open-Meteo when no key is set | optional |
| `crypto` | CoinGecko | none |
| `covid` | disease.sh | none |
| `exchange` (the optional extra API) | open.er-api.com | none |

## How it maps to the task

| Requirement | Where |
|---|---|
| Wrap each API as a LangChain tool | `tools.py`, one `@tool` per API |
| MCP metadata endpoints | `server.py`, resources `apis://catalog` and `apis://{name}/metadata` |
| MCP query endpoint | `server.py`, tool `query_api(api, params)` |
| Combine the tools into an agent | `agent.py`, tools loaded over MCP (stdio) |
| Test the server | `tests/test_mcp.py`, which starts the real server and calls it |

## Setup and run

```bash
# from the repo root
source .venv/bin/activate
pip install -r phase-3/module-6-mcp/requirements.txt
cd phase-3/module-6-mcp
cp .env.example .env            # then add GOOGLE_API_KEY
python agent.py "What is the weather in Ramallah, and the bitcoin price in ILS?"
python -m pytest -q             # no network or API key needed
```

## Design

- **The metadata is generated from the tools**, so the catalog cannot drift from the code.
- **Errors come back as `{"error", "hint"}`.** The agent can correct itself, and a request URL that holds an API key is never shown.
- **Python does the arithmetic.** In the first live run the model multiplied a price by an exchange rate itself and got a wrong total. `get_exchange_rate` now takes an `amount` and returns the converted value.
- **The OpenWeatherMap path is tested with mocked responses only**, because no key was available. Live weather runs used Open-Meteo.
- **COVID-19 totals are historical.** disease.sh still answers, but countries have mostly stopped reporting.
