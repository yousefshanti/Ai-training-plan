"""LangChain tools: one @tool per external API, plus the metadata that the MCP server publishes.

Tools never raise on a bad input or a network problem: they return {"error", "hint"} so the agent can recover.
"""
from __future__ import annotations

import os
from urllib.parse import quote

import requests
from langchain_core.tools import tool

TIMEOUT_S = 15


class APIError(Exception):
    """An expected failure, with a hint that tells the agent what to do next."""

    def __init__(self, message: str, hint: str):
        super().__init__(message)
        self.hint = hint


def _get(url: str, params: dict | None = None) -> dict:
    # Only the error type is reported: the full message holds the URL, which can contain an API key.
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT_S)
    except requests.RequestException as e:
        raise APIError(f"API unreachable ({type(e).__name__}).", "Tell the user this source is unavailable now.") from None
    if resp.status_code == 404:
        raise APIError("Not found (HTTP 404).", "Check the spelling of the name, or use the English name.")
    if resp.status_code == 429:
        raise APIError("Rate limit reached (HTTP 429).", "Do not retry now. Tell the user to try again in a minute.")
    if resp.status_code != 200:
        raise APIError(f"API returned HTTP {resp.status_code}.", "Tell the user this source is unavailable now.")
    try:
        return resp.json()
    except ValueError:
        raise APIError("API returned invalid JSON.", "Tell the user this source is unavailable now.") from None


def _handle(fn, *args) -> dict:
    try:
        return fn(*args)
    except APIError as e:
        return {"error": str(e), "hint": e.hint}
    except (KeyError, IndexError, TypeError) as e:
        return {"error": f"API returned an unexpected format ({type(e).__name__}).",
                "hint": "Tell the user this source is unavailable now."}


def _openweathermap(city: str, key: str) -> dict:
    d = _get("https://api.openweathermap.org/data/2.5/weather", {"q": city, "units": "metric", "appid": key})
    return {"city": d["name"], "country": d["sys"]["country"], "temperature_c": d["main"]["temp"],
            "humidity_pct": d["main"]["humidity"], "wind_kmh": round(d["wind"]["speed"] * 3.6, 1),
            "source": "OpenWeatherMap"}


def _open_meteo(city: str) -> dict:
    found = _get("https://geocoding-api.open-meteo.com/v1/search", {"name": city, "count": 1}).get("results")
    if not found:
        raise APIError(f"City '{city}' not found.", "Check the spelling, and pass the city name only.")
    place = found[0]
    now = _get("https://api.open-meteo.com/v1/forecast", {
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m"})["current"]
    return {"city": place["name"], "country": place.get("country_code"), "temperature_c": now["temperature_2m"],
            "humidity_pct": now["relative_humidity_2m"], "wind_kmh": now["wind_speed_10m"], "source": "Open-Meteo"}


def _weather(city: str) -> dict:
    key = os.getenv("OPENWEATHERMAP_API_KEY")
    return _openweathermap(city, key) if key else _open_meteo(city)


def _crypto(coin_id: str) -> dict:
    coin = coin_id.strip().lower()
    d = _get("https://api.coingecko.com/api/v3/simple/price",
             {"ids": coin, "vs_currencies": "usd", "include_24hr_change": "true"})
    if coin not in d:
        raise APIError(f"Unknown coin '{coin_id}'.", "Use the CoinGecko id, e.g. 'bitcoin' or 'ethereum', not the symbol.")
    return {"coin": coin, "price_usd": d[coin]["usd"], "change_24h_pct": d[coin].get("usd_24h_change"),
            "source": "CoinGecko"}


def _covid(country: str | None) -> dict:
    base = "https://disease.sh/v3/covid-19/"
    d = _get(base + (f"countries/{quote(country, safe='')}" if country else "all"))
    return {"scope": d.get("country", "Global"), "cases": d["cases"], "deaths": d["deaths"],
            "recovered": d["recovered"], "active": d["active"], "source": "disease.sh"}


def _exchange(base: str, target: str, amount: float) -> dict:
    base, target = base.strip().upper(), target.strip().upper()
    d = _get(f"https://open.er-api.com/v6/latest/{quote(base, safe='')}")
    if d.get("result") != "success" or target not in d["rates"]:
        raise APIError(f"Unknown currency pair {base}/{target}.", "Use 3-letter ISO codes such as USD, EUR, ILS or JOD.")
    return {"base": base, "target": target, "rate": d["rates"][target], "amount": amount,
            "converted": round(amount * d["rates"][target], 2), "updated": d["time_last_update_utc"],
            "source": "open.er-api.com"}


@tool(parse_docstring=True)
def get_weather(city: str) -> dict:
    """Get the current weather in a city: temperature (C), humidity (%) and wind (km/h).

    Args:
        city: City name in English, without the country, e.g. "Ramallah".
    """
    return _handle(_weather, city)


@tool(parse_docstring=True)
def get_crypto_price(coin_id: str) -> dict:
    """Get the current price of a cryptocurrency in USD and its 24-hour change (%).

    Args:
        coin_id: CoinGecko coin id, e.g. "bitcoin" or "ethereum" (not the symbol BTC).
    """
    return _handle(_crypto, coin_id)


@tool(parse_docstring=True)
def get_covid_stats(country: str | None = None) -> dict:
    """Get cumulative COVID-19 statistics: cases, deaths, recovered and active.

    Args:
        country: Country name in English, e.g. "Jordan". Omit for global totals.
    """
    return _handle(_covid, country)


@tool(parse_docstring=True)
def get_exchange_rate(base: str, target: str, amount: float = 1) -> dict:
    """Convert an amount from one currency to another at today's rate. Use it for every currency conversion.

    Args:
        base: ISO code of the currency to convert from, e.g. "USD".
        target: ISO code of the currency to convert to, e.g. "ILS".
        amount: Amount in the base currency, e.g. a price returned by another tool.
    """
    return _handle(_exchange, base, target, amount)


# API name -> its tool and the facts that a client cannot read from the tool itself.
APIS = {
    "weather": {"tool": get_weather, "provider": "OpenWeatherMap, or Open-Meteo when no key is set",
                "auth": "OPENWEATHERMAP_API_KEY (optional)", "example": {"city": "Ramallah"}},
    "crypto": {"tool": get_crypto_price, "provider": "CoinGecko", "auth": "none", "example": {"coin_id": "bitcoin"}},
    "covid": {"tool": get_covid_stats, "provider": "disease.sh", "auth": "none", "example": {"country": "Jordan"}},
    "exchange": {"tool": get_exchange_rate, "provider": "open.er-api.com", "auth": "none",
                 "example": {"base": "USD", "target": "ILS", "amount": 100}},
}


def metadata(name: str) -> dict:
    api = APIS[name]
    return {"name": name, "tool": api["tool"].name, "description": api["tool"].description,
            "provider": api["provider"], "auth": api["auth"], "parameters": api["tool"].args, "example": api["example"]}
