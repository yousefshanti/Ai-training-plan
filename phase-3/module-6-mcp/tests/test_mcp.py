"""No network or API key needed: HTTP is mocked, and the server is started for real over stdio."""
import asyncio
import json
import sys
from pathlib import Path

import pytest
import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import tools

SERVER = str(Path(__file__).parent.parent / "server.py")


class Resp:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        if self.body is None:
            raise ValueError
        return self.body


@pytest.fixture
def http(monkeypatch):
    """Answer each URL that contains a given text with a fixed response; record the calls."""
    routes, calls = {}, []

    def get(url, params=None, timeout=None):
        calls.append((url, params))
        reply = next(r for part, r in routes.items() if part in url)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(tools.requests, "get", get)
    monkeypatch.delenv("OPENWEATHERMAP_API_KEY", raising=False)
    routes["calls"] = calls
    return routes


def test_weather_without_key_uses_open_meteo(http):
    http["geocoding"] = Resp({"results": [{"name": "Ramallah", "country_code": "PS", "latitude": 1, "longitude": 2}]})
    http["forecast"] = Resp({"current": {"temperature_2m": 12, "relative_humidity_2m": 60, "wind_speed_10m": 9}})
    out = tools.get_weather.invoke({"city": "Ramallah"})
    assert out["temperature_c"] == 12 and out["source"] == "Open-Meteo"


def test_weather_with_key_uses_openweathermap(http, monkeypatch):
    monkeypatch.setenv("OPENWEATHERMAP_API_KEY", "k")
    http["openweathermap"] = Resp({"name": "Ramallah", "sys": {"country": "PS"},
                                   "main": {"temp": 12, "humidity": 60}, "wind": {"speed": 10}})
    out = tools.get_weather.invoke({"city": "Ramallah"})
    assert out["wind_kmh"] == 36.0 and out["source"] == "OpenWeatherMap"


def test_unknown_city_and_coin_return_hints(http):
    http["geocoding"] = Resp({})
    http["coingecko"] = Resp({})
    assert "not found" in tools.get_weather.invoke({"city": "Xyz"})["error"]
    assert "CoinGecko id" in tools.get_crypto_price.invoke({"coin_id": "BTC"})["hint"]


def test_covid_global_and_country(http):
    body = {"cases": 1, "deaths": 2, "recovered": 3, "active": 4}
    http["/all"] = Resp(body)
    http["/countries/"] = Resp({**body, "country": "S. Korea"})
    assert tools.get_covid_stats.invoke({})["scope"] == "Global"
    tools.get_covid_stats.invoke({"country": "a/b"})
    assert http["calls"][-1][0].endswith("countries/a%2Fb")


def test_exchange_rate(http):
    http["er-api"] = Resp({"result": "success", "rates": {"ILS": 3.5}, "time_last_update_utc": "now"})
    assert tools.get_exchange_rate.invoke({"base": "usd", "target": "ils"})["rate"] == 3.5
    out = tools.get_exchange_rate.invoke({"base": "USD", "target": "ILS", "amount": 200})
    assert out["converted"] == 700.0
    assert "error" in tools.get_exchange_rate.invoke({"base": "USD", "target": "ZZZ"})


@pytest.mark.parametrize("reply", [Resp({}, 429), Resp({}, 500), Resp(None), Resp({"bitcoin": {}}),
                                   requests.ConnectionError("https://x/?appid=SECRET")])
def test_failures_become_errors_and_never_leak_the_url(http, reply):
    http["coingecko"] = reply
    out = tools.get_crypto_price.invoke({"coin_id": "bitcoin"})
    assert set(out) == {"error", "hint"} and "SECRET" not in str(out)


def test_server_over_stdio():
    async def run():
        async with stdio_client(StdioServerParameters(command=sys.executable, args=[SERVER])) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                names = {t.name for t in (await s.list_tools()).tools}
                assert names == {"query_api"} | {a["tool"].name for a in tools.APIS.values()}
                catalog = json.loads((await s.read_resource("apis://catalog")).contents[0].text)
                assert {a["name"] for a in catalog} == set(tools.APIS)
                one = json.loads((await s.read_resource("apis://crypto/metadata")).contents[0].text)
                assert "coin_id" in one["parameters"]
                with pytest.raises(Exception, match="Unknown API"):
                    await s.read_resource("apis://nope/metadata")
                for args, text in [({"api": "nope", "params": {}}, "Unknown API"),
                                   ({"api": "weather", "params": {}}, "Invalid parameters")]:
                    assert text in (await s.call_tool("query_api", args)).content[0].text
    asyncio.run(run())
