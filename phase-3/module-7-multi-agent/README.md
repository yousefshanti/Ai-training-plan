# Lead Qualification Crew

Phase 3 · Modules 7 and 8. A CrewAI system that qualifies sales leads: outreach history → research → scoring → report. Module 8 continues the same project with Langfuse tracing and an evaluation.

**All companies and contacts in `data/` are fictional.** Only the news items are real.

## Module 7: the crew

| Agent | Job | Tools | Memory |
|---|---|---|---|
| Lead Researcher | finds matching companies, their outreach history and sector news | `company_database_lookup`, `outreach_csv_lookup`, `web_search` (Google News) | on |
| Lead Scoring Analyst | scores every lead | `score_leads` | off: a score must depend on current data only |
| Report Writer | writes the report for a sales manager | none | on |

Each agent's role, goal and back-story are in `crew.py`. Memory uses Gemini embeddings and is stored in `.memory/` (gitignored).

**Python computes the score and the LLM only copies it.** Rubric, 100 points: company size 30, revenue 20, outreach engagement 35, decision-maker contact 15. Hot is 70 or more, Warm is 45 or more, and the rest is Cold. A company that declined contact is Disqualified.

## Module 8: tracing and evaluation

`tracing.py` sends every agent, tool and LLM call to Langfuse as one trace. Without Langfuse keys the crew runs normally and sends nothing.

`evaluate.py` runs three fixed questions, including one with no matching leads:

- **Rule checks (no LLM):** all leads covered, no extra leads, scores copied exactly, all report sections present.
- **LLM judge (1-5):** groundedness and actionability, graded by a different model than the one the crew uses.

With tracing on, each score is attached to its trace. Results: [eval_results.md](eval_results.md).

## Setup and run

CrewAI does not support Python 3.14, so this project has its own environment.

```bash
# from the repo root
python3.12 -m venv .venv-crewai
source .venv-crewai/bin/activate
pip install -r phase-3/module-7-multi-agent/requirements.txt
cd phase-3/module-7-multi-agent
cp .env.example .env            # then add GOOGLE_API_KEY, and the Langfuse keys for tracing
python crew.py "Find potential leads in the healthcare sector in the US."
python evaluate.py              # all cases, about 3 minutes because of the free-tier pause
python evaluate.py --summary    # rebuild eval_results.md
python -m pytest -q             # no network or API key needed
```

**Free-tier limits:** Gemini allows 15 requests per minute for `gemini-3.5-flash-lite`. The crew is capped at 10, but memory makes extra calls outside that cap, so a run can log a 429 error, retry and still finish.
