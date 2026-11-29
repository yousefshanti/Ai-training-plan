# Water Utility Monitoring Agent

Phase 3 · Module 5 (LangChain & Building Agents). This is a LangChain v1 agent that helps a water utility manager monitor, analyze and report on 30 days of hourly meter data.

```
water-agent/
├── data/water_meter_30days.csv   # 3 meters × 720 hourly readings, 2025-10-01 → 2025-10-30
├── analysis.py                   # pure pandas logic (no LangChain), unit-tested
├── tools.py                      # @tool wrappers + Open-Meteo weather tool
├── agent.py                      # create_agent, system prompt, CLI chat loop
├── explore.ipynb                 # data exploration + plots with anomalies marked
├── demo.ipynb                    # agent answers to the test questions + failure cases
└── tests/                        # pytest: analysis, error cases, mocked weather, missing data
```

## Setup

```bash
# from the repo root (uses the shared .venv)
source .venv/bin/activate
pip install -r phase-3/module-5/water-agent/requirements.txt
cd phase-3/module-5/water-agent
cp .env.example .env               # then fill in the key for your provider
```

Switching provider only takes a change in `.env`, with no code change:

| Setting | Gemini (default) | Groq | OpenAI |
|---|---|---|---|
| `LLM_PROVIDER` | `gemini` | `groq` | `openai` |
| `LLM_MODEL` | `gemini-3.6-flash` | `openai/gpt-oss-120b` | e.g. `gpt-5-mini` (verify the name) |
| key | `GOOGLE_API_KEY` | `GROQ_API_KEY` | `OPENAI_API_KEY` |

In testing, Gemini followed the rules better than Groq:
- **Relative dates:** it read "last week" correctly as Oct 24–30.
- **Weather:** it compared against the 3 days before.
- **Arithmetic:** it did no math of its own.

Groq's free tier also limits you to 8,000 tokens per minute.

## Run

```bash
python agent.py                                    # interactive chat (remembers the conversation)
python agent.py "Compare the efficiency of the three meters."   # one question
python -m pytest -q                                # 30 tests, no network or API key needed
```

In the notebooks, select the repo's `.venv` interpreter as the kernel.

## Design

**Python computes and the LLM reasons.** Every number comes from a pandas function in `analysis.py`. The LLM picks the tools, reads their results, and explains causes and actions. The system prompt forbids it from doing arithmetic itself.

**There are four general tools, and each takes optional `meter_id`, `start_date` and `end_date` arguments** (dates are `YYYY-MM-DD` and inclusive):

| Tool | Returns |
|---|---|
| `get_meter_data` | flow/pressure/temp/volume stats; for periods of 7 days or less, each day's volume vs the meter's normal day |
| `detect_anomalies` | counts per meter × type (`flow_spike`, `pressure_drop`, `both`) + most severe events (capped); `threshold_k` parameter |
| `calculate_metrics` | total demand, leak volume, efficiency, per meter + combined, with assumptions |
| `get_weather` | Open-Meteo historical archive: daily max/min temperature and rain |

**Tool docstrings are the interface.** `@tool(parse_docstring=True)` turns each `Args:` section into the argument descriptions the model sees. The system prompt holds only the role, the rules and the report format.

**Tools never crash the agent.** Each one returns compact JSON. Every failure comes back as `{"error", "hint"}`:

- **Unknown meter:** the hint lists the valid meters.
- **Dates outside the data:** the hint states the available range. A period that only partly overlaps is clipped, with a note.
- **NaN values:** they are skipped and counted (`missing_values_skipped`).
- **Rows with a broken timestamp:** they are dropped.
- **Weather API timeout, HTTP error or bad format:** the agent is told to continue without weather.
- **Any unexpected exception:** it is reported as an error instead of being raised.

### Anomaly detection: per-meter IQR fences

- `flow_spike` when flow > Q3 + k·IQR, and `pressure_drop` when pressure < Q1 − k·IQR. The default is k = 1.5.
- The quartiles come from **each meter's own full 30 days**:
  - **Per meter**, because each meter has its own normal level. METER_003 runs at about 1.81 L/s against 1.19 for the others, so a single global threshold would be wrong.
  - **Full history**, so that a one-week query still uses a stable baseline.
- **Why IQR and not z-score:** the spikes inflate the mean and std, which hides smaller spikes, while quartiles barely move. A robust z-score (MAD > 3.5) caught only half of METER_001's visible spikes.

### Metric definitions (assumptions)

The data has no supply/inflow column, so these are explicit estimates:

- `total_demand_m3 = Σ Water_Volume`
- `leak_volume_m3 = Σ max(0, volume − meter's median hourly volume)` over flow-spike hours only
- `efficiency_pct = (total − leak) / total × 100`

This measures the share of volume that is not abnormal excess. It is **not** true non-revenue water. Pressure drops are flagged but add no leak volume.

## Results (k = 1.5, full month)

| Meter | Flow spikes | Pressure drops | Total demand m³ | Leak m³ | Efficiency |
|---|---|---|---|---|---|
| METER_001 | 12 | 8 | 3110.4 | 42.2 | 98.64 % |
| METER_002 | 12 | 6 | 3101.6 | 41.4 | 98.67 % |
| METER_003 | 18 | 3 | 4734.0 | 81.5 | 98.28 % |
| Combined | 42 | 17 | 10946.0 | 165.1 | 98.49 % |

No hour has both a spike and a drop. With k = 3, only the extreme events remain (3 / 2 / 14 spikes).

## Assumptions and limits

- **Location:** assumed to be Ramallah, Palestine (31.90, 35.20), because the data has no location.
- **The data looks synthetic:** it has no gaps, a flat hourly profile and uniform-looking noise. The real weather may therefore not explain the spikes, and the agent is told to say "weather does not explain it" rather than force a link. Example: Oct 24 (25.3 °C) was cooler than Oct 23 (30.6 °C).
- **No day/night cycle:** hourly mean flow is flat, so Minimum Night Flow analysis does not apply.
- **Volume ≈ flow × 3.6:** volume carries the same signal as flow.
- **Groq free tier (if you switch to it):** 8,000 tokens per minute. The model retries on a 429 (`max_retries=6`), so a full demo run takes about 6 minutes. Gemini 3 ignores `temperature`, so it is not sent.
- **OpenAI default model:** the `openai` default name is unverified, because no OpenAI key was available. Set `LLM_MODEL` explicitly.
