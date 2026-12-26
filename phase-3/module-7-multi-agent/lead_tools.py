"""Tools for the crew: company database lookup, outreach CSV lookup, web search and rule-based scoring.

The score is computed in Python, never by the LLM, so the same lead always gets the same score.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.etree import ElementTree

import requests
from crewai.tools import tool

DATA = Path(__file__).parent / "data"
COUNTRY_ALIASES = {"usa": "us", "united states": "us", "united states of america": "us", "u.s.": "us", "america": "us"}
ENGAGEMENT = {"meeting_requested": 35, "replied": 25, "opened": 10, "no_response": 0}
DECISION_ROLES = ("chief", "vp", "director", "head")


def _rows(name: str) -> list[dict]:
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _country(value: str) -> str:
    value = value.strip().lower()
    return COUNTRY_ALIASES.get(value, value)


def find_companies(sector: str, country: str) -> list[dict]:
    return [r for r in _rows("companies.csv")
            if r["sector"].lower() == sector.strip().lower() and r["country"].lower() == _country(country)]


def outreach_by_company() -> dict[str, dict]:
    return {r["company"]: r for r in _rows("outreach.csv")}


def score(company: dict, outreach: dict | None) -> dict:
    """Rubric (max 100): size 30, revenue 20, engagement 35, decision maker 15. A declined lead is disqualified."""
    employees, revenue = int(company["employees"]), float(company["revenue_musd"])
    status = outreach["status"] if outreach else "no_response"
    if status == "declined":
        return {"company": company["company"], "score": 0, "tier": "Disqualified", "breakdown": {}, "status": status}
    parts = {
        "size": 30 if employees >= 1000 else 20 if employees >= 200 else 10,
        "revenue": 20 if revenue >= 100 else 12 if revenue >= 20 else 5,
        "engagement": ENGAGEMENT[status],
        "decision_maker": 15 if company["contact_role"].lower().startswith(DECISION_ROLES) else 0,
    }
    total = sum(parts.values())
    tier = "Hot" if total >= 70 else "Warm" if total >= 45 else "Cold"
    return {"company": company["company"], "score": total, "tier": tier, "breakdown": parts, "status": status}


def score_companies(names: list[str]) -> list[dict]:
    companies = {r["company"].lower(): r for r in _rows("companies.csv")}
    outreach = outreach_by_company()
    results = []
    for name in names:
        row = companies.get(name.strip().lower())
        results.append(score(row, outreach.get(row["company"])) if row else
                       {"company": name, "error": "Not in the company database, so it cannot be scored."})
    return sorted(results, key=lambda r: -r.get("score", -1))


@tool("company_database_lookup")
def company_database_lookup(sector: str, country: str) -> str:
    """Find companies in our database by sector and country. Returns size, revenue and contact person.
    Use the country name or code, e.g. sector="Healthcare", country="US"."""
    found = find_companies(sector, country)
    if found:
        return json.dumps(found)
    rows = _rows("companies.csv")
    return json.dumps({"error": f"No companies for sector '{sector}' in '{country}'.",
                       "available_sectors": sorted({r["sector"] for r in rows}),
                       "available_countries": sorted({r["country"] for r in rows}),
                       "hint": "Retry only if one of these means the same thing. Otherwise report that there are no leads."})


@tool("outreach_csv_lookup")
def outreach_csv_lookup(companies: list[str]) -> str:
    """Read the client outreach history (last contact, channel, status, note) for a list of company names."""
    history = outreach_by_company()
    return json.dumps([history.get(c, {"company": c, "status": "no_response", "note": "No outreach recorded"})
                       for c in companies])


@tool("web_search")
def web_search(query: str) -> str:
    """Search Google News for articles from the last year about a sector: trends and buying signals.
    Use 2-5 keywords, e.g. "US hospital water efficiency". Returns titles, sources, dates and links."""
    try:
        resp = requests.get("https://news.google.com/rss/search", timeout=15,
                            params={"q": f"{query} when:1y", "hl": "en-US", "gl": "US", "ceid": "US:en"})
        resp.raise_for_status()
        items = ElementTree.fromstring(resp.content).findall("channel/item")[:5]
    except (requests.RequestException, ElementTree.ParseError) as e:  # the crew must continue without the web
        return json.dumps({"error": f"Web search failed ({type(e).__name__}).", "hint": "Continue without web results and say so."})
    if not items:
        return json.dumps({"error": "No articles found.", "hint": "Retry once with fewer keywords, or continue without web results."})
    return json.dumps([{"title": i.findtext("title"), "source": i.findtext("source"), "date": i.findtext("pubDate"),
                        "link": i.findtext("link")} for i in items])


@tool("score_leads")
def score_leads(companies: list[str]) -> str:
    """Score a list of company names with the fixed 100-point rubric. Returns score, tier and breakdown, best first."""
    return json.dumps(score_companies(companies))
