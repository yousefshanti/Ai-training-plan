"""No network or API key needed."""
import json
from types import SimpleNamespace

import pytest

import lead_tools as t
from crew import SECTIONS, build_crew
from evaluate import rule_checks


def report(rows, sections=SECTIONS):
    table = "| Company | Score | Tier | Outreach status |\n|---|---|---|---|\n" + "\n".join(f"| {' | '.join(r)} |" for r in rows)
    return "\n\n".join(s + ("\n" + table if s == "## Ranked leads" and rows else "\ntext") for s in sections)


GOOD = [["Nordwind Energie", "100 / 100", "Hot", "x"], ["**Solarfeld Technik**", "32", "Cold", "x"]]


def test_every_outreach_row_belongs_to_a_company_with_a_known_status():
    names = {r["company"] for r in t._rows("companies.csv")}
    for r in t.outreach_by_company().values():
        assert r["company"] in names and r["status"] in {*t.ENGAGEMENT, "declined"}


@pytest.mark.parametrize("name,score,tier", [
    ("Northlake Regional Hospital", 100, "Hot"), ("Cedar Valley Clinics", 72, "Hot"),
    ("Granite Peak Hotels", 75, "Hot"), ("BrightPath Diagnostics", 42, "Cold"),
    ("Atlas Bottling", 47, "Warm"),              # no outreach recorded
    ("MedBridge Telehealth", 0, "Disqualified"),  # declined
])
def test_score(name, score, tier):
    [r] = t.score_companies([name])
    assert (r["score"], r["tier"]) == (score, tier)


def test_unknown_company_is_not_scored():
    assert "error" in t.score_companies(["Made Up Inc"])[0]


@pytest.mark.parametrize("country", ["US", "usa", "United States"])
def test_country_aliases(country):
    assert len(t.find_companies("healthcare", country)) == 6


def test_lookup_without_match_lists_the_options():
    out = json.loads(t.company_database_lookup.run(sector="Agriculture", country="Japan"))
    assert "Healthcare" in out["available_sectors"]


def test_web_search_parses_news_and_survives_failures(monkeypatch):
    xml = b"<rss><channel><item><title>A</title><link>L</link><pubDate>D</pubDate><source>S</source></item></channel></rss>"
    reply = SimpleNamespace(content=xml, raise_for_status=lambda: None)
    monkeypatch.setattr(t.requests, "get", lambda *a, **k: reply)
    assert json.loads(t.web_search.run(query="x")) == [{"title": "A", "source": "S", "date": "D", "link": "L"}]
    reply.content = b"not xml"
    assert "error" in json.loads(t.web_search.run(query="x"))


def test_crew_has_three_agents_in_order(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "k")
    crew = build_crew(use_memory=False)
    assert [a.role for a in crew.agents] == ["Lead Researcher", "Lead Scoring Analyst", "Report Writer"]
    assert all(a.goal and a.backstory for a in crew.agents)


def test_rule_checks_accept_a_correct_report():
    assert set(rule_checks(report(GOOD), "Energy", "Germany").values()) == {1.0}
    assert set(rule_checks(report([]), "Agriculture", "Japan").values()) == {1.0}


@pytest.mark.parametrize("rows,failed", [
    (GOOD[:1], "coverage"),
    ([GOOD[0], ["Solarfeld Technik", "33", "Cold", "x"]], "score_accuracy"),
    (GOOD + [["Made Up Inc", "90", "Hot", "x"]], "no_extra_leads"),
])
def test_rule_checks_catch_errors(rows, failed):
    assert rule_checks(report(rows), "Energy", "Germany")[failed] < 1


def test_rule_checks_catch_a_missing_section():
    assert rule_checks(report(GOOD, SECTIONS[:-1]), "Energy", "Germany")["sections"] < 1
