"""CrewAI lead-qualification pipeline: outreach history -> research -> scoring -> report.

Run: python crew.py "Find potential leads in the healthcare sector in the US."
"""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")  # CrewAI reads this when it is imported

from crewai import LLM, Agent, Crew, Process, Task  # noqa: E402
from crewai.memory.unified_memory import Memory  # noqa: E402

# One warning per LLM call about approximate token counts; it hides the real messages.
logging.getLogger("crewai.llms.base_llm").setLevel(logging.ERROR)

from lead_tools import company_database_lookup, outreach_csv_lookup, score_leads, web_search  # noqa: E402
from tracing import flush, start_tracing  # noqa: E402

SECTIONS = ["## Summary", "## Ranked leads", "## Lead details", "## Next actions", "## Sources and limits"]


def _embed(texts: list[str]) -> list[list[float]]:
    # CrewAI's own Google embedder needs chromadb; this call does the same without that dependency.
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])
    return [e.values for e in client.models.embed_content(model="gemini-embedding-001", contents=texts).embeddings]


def _memory(llm: LLM) -> Memory:
    return Memory(llm=llm, storage=str(HERE / ".memory"), embedder=_embed)


def build_crew(use_memory: bool = True) -> Crew:
    if not os.getenv("GOOGLE_API_KEY"):
        raise SystemExit("GOOGLE_API_KEY is not set. Add it to .env (see .env.example).")
    llm = LLM(model="gemini/" + os.getenv("LLM_MODEL", "gemini-3.5-flash-lite"), api_key=os.environ["GOOGLE_API_KEY"])
    memory = _memory(llm) if use_memory else False

    researcher = Agent(
        role="Lead Researcher",
        goal="Find every company in our database that matches the request, with its outreach history and sector context",
        backstory="You spent ten years in B2B market research. You trust records over assumptions, "
                  "and you never add a company that is not in the database.",
        tools=[company_database_lookup, outreach_csv_lookup, web_search],
        memory=memory,  # remembers sector research from earlier runs
        llm=llm, max_iter=8)
    scorer = Agent(
        role="Lead Scoring Analyst",
        goal="Score every researched lead with the fixed rubric",
        backstory="You are a sales-operations analyst who believes a score is only useful when it is repeatable.",
        tools=[score_leads],
        memory=False,  # a score must depend on the current data only, never on an earlier run
        llm=llm, max_iter=4)
    writer = Agent(
        role="Report Writer",
        goal="Turn the research and the scores into a short report that a sales manager can act on",
        backstory="You are a former sales manager. You write short reports, lead with the decision, "
                  "and separate facts from suggestions.",
        tools=[],
        memory=memory,  # remembers earlier reports
        llm=llm, max_iter=4)

    research = Task(
        description="Request: {query}\n"
                    "1. Look up matching companies in the database.\n"
                    "2. Read the outreach history of all of them in one call.\n"
                    "3. Do one web search for recent news in this sector and country.\n"
                    "If the database has no match, say so and stop. Never replace the sector or country with another one.",
        expected_output="All matching companies with their database fields, outreach status and note, "
                        "then 2-3 relevant news items with their dates and links.",
        agent=researcher)
    scoring = Task(
        description="Score all companies from the research in one score_leads call. Copy the scores exactly. "
                    "If there are no companies, answer 'No leads to score' without calling the tool.",
        expected_output="Each company with its score, tier and breakdown, best first.",
        agent=scorer, context=[research])
    report = Task(
        description="Write the lead report for this request: {query}\n"
                    "Use exactly these headings: " + ", ".join(SECTIONS) + ".\n"
                    "- Ranked leads: a table with the columns Company | Score | Tier | Outreach status, with every lead "
                    "including disqualified ones. Copy the scores exactly. With no leads, write 'No matching leads' and no table.\n"
                    "- Next actions: one concrete step per Hot or Warm lead that follows from its outreach note. "
                    "Never suggest contacting a disqualified lead.\n"
                    "- Sources and limits: the web links used, and that the company data is fictional sample data.\n"
                    "Use only facts from the research and the scores.",
        expected_output="A markdown report, without a code fence around it.",
        agent=writer, context=[research, scoring])

    return Crew(agents=[researcher, scorer, writer], tasks=[research, scoring, report],
                process=Process.sequential, memory=memory, tracing=False,
                max_rpm=10)  # stay under the free-tier limit of the Gemini API


def run(query: str, use_memory: bool = True) -> dict:
    result = build_crew(use_memory).kickoff(inputs={"query": query})
    return {"report": result.raw, "research": result.tasks_output[0].raw, "scores": result.tasks_output[1].raw,
            "tokens": result.token_usage.total_tokens}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit('Usage: python crew.py "Find potential leads in the healthcare sector in the US."')
    start_tracing()
    try:
        print(run(" ".join(sys.argv[1:]))["report"])
    finally:
        flush()
