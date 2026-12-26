"""Module 8: benchmark the crew on fixed questions and send the scores to Langfuse.

Rule checks compare the report with the database and the Python rubric, so they need no LLM.
An LLM judge adds two softer scores (1-5): groundedness and actionability.

Run: python evaluate.py [case]   -> prints the scores and writes eval_results/<case>.json
     python evaluate.py --summary -> builds eval_results.md from those files
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from google import genai
from google.genai import types
from langfuse import get_client
from pydantic import BaseModel, Field

from crew import SECTIONS, run
from lead_tools import find_companies, score_companies
from tracing import enabled, flush, start_tracing

HERE = Path(__file__).parent
RESULTS = HERE / "eval_results"
CASES = {
    "healthcare-us": ("Find potential leads in the healthcare sector in the US.", "Healthcare", "US"),
    "energy-germany": ("Find potential leads in the energy sector in Germany.", "Energy", "Germany"),
    "no-match": ("Find potential leads in the agriculture sector in Japan.", "Agriculture", "Japan"),
}
MIN_JUDGE = 4
PAUSE_S = 60  # the Gemini free tier allows 15 requests per minute, and one case uses about 10


class Verdict(BaseModel):
    groundedness: int = Field(ge=1, le=5, description="5 = every claim is supported by the evidence, 1 = mostly invented")
    actionability: int = Field(ge=1, le=5, description="5 = a sales manager knows exactly what to do next, 1 = no use. "
                                                       "With no leads, 5 = the report says so clearly.")
    reason: str


def table_rows(report: str) -> dict[str, list[str]]:
    """Company -> the other cells, from the table in the 'Ranked leads' section."""
    section = report.partition("## Ranked leads")[2].partition("\n## ")[0]
    rows = [[c.strip(" *") for c in line.strip().strip("|").split("|")]
            for line in section.splitlines() if line.strip().startswith("|")]
    return {r[0]: r[1:] for r in rows[2:]}  # skip the header and the separator


def rule_checks(report: str, sector: str, country: str) -> dict[str, float]:
    expected = {r["company"]: r for r in score_companies([c["company"] for c in find_companies(sector, country)])}
    rows = table_rows(report)
    right = [n for n, r in expected.items()
             if n in rows and [rows[n][0].removesuffix("/ 100").removesuffix("/100").strip(), rows[n][1]] == [str(r["score"]), r["tier"]]]
    return {
        "coverage": len(expected.keys() & rows.keys()) / len(expected) if expected else 1.0,
        "no_extra_leads": float(rows.keys() <= expected.keys()),
        "score_accuracy": len(right) / len(expected) if expected else 1.0,
        "sections": sum(s in report for s in SECTIONS) / len(SECTIONS),
    }


def judge(query: str, evidence: str, report: str) -> Verdict:
    # Gemini often answers 503 (overloaded) or 429 (rate limit) for a moment; wait and retry instead of losing the run.
    retry = types.HttpRetryOptions(attempts=6, initial_delay=5, max_delay=60, http_status_codes=[429, 500, 503])
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"], http_options=types.HttpOptions(retry_options=retry))
    reply = client.models.generate_content(
        model=os.getenv("JUDGE_MODEL", "gemini-3.6-flash"),  # not the crew's model: a model should not grade itself
        contents=f"Grade this lead report strictly. Treat the evidence as the only source of truth.\n\n"
                 f"REQUEST:\n{query}\n\nEVIDENCE:\n{evidence}\n\nREPORT:\n{report}",
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Verdict))
    return Verdict.model_validate_json(reply.text)


def evaluate(name: str) -> dict:
    query, sector, country = CASES[name]
    langfuse = get_client()
    with langfuse.start_as_current_observation(name=f"lead-crew-eval:{name}", as_type="evaluator", input=query) as span:
        start = time.time()
        out = run(query, use_memory=False)  # each case must be independent of earlier runs
        seconds = round(time.time() - start, 1)
        checks = rule_checks(out["report"], sector, country)
        verdict = judge(query, out["research"] + "\n\n" + out["scores"], out["report"])
        scores = {**checks, "groundedness": verdict.groundedness, "actionability": verdict.actionability}
        span.update(output=out["report"], metadata={"seconds": seconds, "tokens": out["tokens"]})
        for key, value in scores.items():
            langfuse.score_current_trace(name=key, value=float(value), data_type="NUMERIC",
                                         comment=verdict.reason if key in Verdict.model_fields else None)
        passed = all(v == 1 for v in checks.values()) and min(verdict.groundedness, verdict.actionability) >= MIN_JUDGE
        return {"case": name, "query": query, "passed": passed, "scores": scores, "judge_reason": verdict.reason,
                "seconds": seconds, "tokens": out["tokens"], "model": os.getenv("LLM_MODEL"),
                "trace": langfuse.get_trace_url() if enabled() else None, "report": out["report"]}


def summary() -> str:
    results = [json.loads((RESULTS / f"{n}.json").read_text()) for n in CASES if (RESULTS / f"{n}.json").exists()]
    keys = list(results[0]["scores"])
    lines = ["# Evaluation results", "",
             f"{sum(r['passed'] for r in results)} of {len(results)} cases passed. A case passes when every rule check is 1.0 "
             f"and both judge scores are at least {MIN_JUDGE}/5.", "",
             "| Case | Passed | " + " | ".join(keys) + " | Seconds | Tokens |", "|---" * (len(keys) + 4) + "|"]
    lines += [f"| {r['case']} | {'yes' if r['passed'] else 'no'} | " + " | ".join(f"{r['scores'][k]:g}" for k in keys)
              + f" | {r['seconds']} | {r['tokens']} |" for r in results]
    for r in results:
        lines += ["", f"## {r['case']}", "", f"**Query:** {r['query']}", "", f"**Judge:** {r['judge_reason']}", "",
                  "<details><summary>Report</summary>", "", r["report"], "", "</details>"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--summary"]:
        (HERE / "eval_results.md").write_text(summary())
        raise SystemExit
    names = sys.argv[1:] or list(CASES)
    if unknown := set(names) - set(CASES):
        raise SystemExit(f"Unknown case: {', '.join(unknown)}. Use: {', '.join(CASES)}")
    start_tracing()
    RESULTS.mkdir(exist_ok=True)
    ok = True
    try:
        for i, name in enumerate(names):
            if i:
                time.sleep(PAUSE_S)
            r = evaluate(name)
            ok = ok and r["passed"]
            (RESULTS / f"{name}.json").write_text(json.dumps(r, indent=2))  # saved now, so a later failure loses nothing
            print(name, "PASS" if r["passed"] else "FAIL", r["scores"], f"{r['seconds']}s", r["judge_reason"], flush=True)
    finally:
        flush()
    raise SystemExit(0 if ok else 1)
