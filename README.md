# Flowless AI Training

My work through the [Flowless AI Training Roadmap](roadmap/): Python foundations, data analysis and data science, generative AI, and a final end-to-end project. Each module has its own folder and a GitHub issue that tracks its practical tasks.

## Progress

**12 of 14 modules complete (86%)**

`█████████████████░░░` 86%

**Currently working on:** Phase 3 – Module 8: AI Evaluation & Benchmarking (built and tested; needs Langfuse keys for live traces)

| Phase | Module | Status | Folder | Issue |
|---|---|:---:|---|---|
| 1 – Foundations | Python, Jupyter search task, GitHub fundamentals | ✅ | [phase-1](phase-1/) | [#1](https://github.com/yousefshanti/Ai-training-plan/issues/1) · [#2](https://github.com/yousefshanti/Ai-training-plan/issues/2) · [#3](https://github.com/yousefshanti/Ai-training-plan/issues/3) |
| 2 – Data Analysis & Data Science | Module 1: Data Fundamentals | ✅ | [module-1-data-fundamentals](phase-2/module-1-data-fundamentals/) | [#4](https://github.com/yousefshanti/Ai-training-plan/issues/4) |
| 2 – Data Analysis & Data Science | Module 2: Data Visualization & EDA | ✅ | [module-2-data-visualization-eda](phase-2/module-2-data-visualization-eda/) | [#5](https://github.com/yousefshanti/Ai-training-plan/issues/5) |
| 2 – Data Analysis & Data Science | Module 3: Time Series Data Analysis | ✅ | [module-3-time-series](phase-2/module-3-time-series/) | [#6](https://github.com/yousefshanti/Ai-training-plan/issues/6) |
| 2 – Data Analysis & Data Science | Module 4: Geospatial Data Analysis | ✅ | [module-4-geospatial](phase-2/module-4-geospatial/) | [#7](https://github.com/yousefshanti/Ai-training-plan/issues/7) |
| 3 – Generative AI | Module 1: Generative AI & Agent Fundamentals | ✅ | [module-1-genai-agent-fundamentals](phase-3/module-1-genai-agent-fundamentals/) | [#8](https://github.com/yousefshanti/Ai-training-plan/issues/8) |
| 3 – Generative AI | Module 2: AI Product Engineering | ✅ | [module-2-ai-product-engineering](phase-3/module-2-ai-product-engineering/) | [#9](https://github.com/yousefshanti/Ai-training-plan/issues/9) |
| 3 – Generative AI | Module 3: Retrieval-Augmented Generation (RAG) — PDF → chunks → MiniLM embeddings → FAISS → Groq LLM. Tuning result: all 18 settings tied at hit rate 1.0 on the 1-page PDF; default pick all-MiniLM-L6-v2, 100-word chunks, k=2. [Run output](phase-3/module-3-rag/rag_pipeline_output.md) | ✅ | [module-3-rag](phase-3/module-3-rag/) | [#10](https://github.com/yousefshanti/Ai-training-plan/issues/10) |
| 3 – Generative AI | Module 4: Prompt Engineering & Context Engineering — code-review agent prompts with prompt variations. [Results](phase-3/module-4-prompt-engineering/results.md) | ✅ | [module-4-prompt-engineering](phase-3/module-4-prompt-engineering/) | [#11](https://github.com/yousefshanti/Ai-training-plan/issues/11) |
| 3 – Generative AI | Module 5: LangChain & Building Agents — water-utility monitoring agent (LangChain v1 `create_agent`, 4 tools: meter data, per-meter IQR anomaly detection, demand/leak/efficiency metrics, Open-Meteo weather). Gemini with automatic Groq fallback; 30 pytest tests. [Demo](phase-3/module-5/water-agent/demo.ipynb) | ✅ | [water-agent](phase-3/module-5/water-agent/) | [#12](https://github.com/yousefshanti/Ai-training-plan/issues/12) |
| 3 – Generative AI | Module 6: Model Context Protocol (MCP) — MCP server for 4 external APIs (weather, crypto, COVID-19, exchange rates) with metadata resources and a query endpoint, used by a LangChain agent on Gemini. 11 pytest tests. | ✅ | [module-6-mcp](phase-3/module-6-mcp/) | [#13](https://github.com/yousefshanti/Ai-training-plan/issues/13) |
| 3 – Generative AI | Module 7: Multi-Agent Systems — CrewAI lead-qualification crew: Researcher, Scoring and Report Writer agents on Gemini, with rule-based scoring. 19 pytest tests, shared with Module 8. | ✅ | [module-7-multi-agent](phase-3/module-7-multi-agent/) | [#14](https://github.com/yousefshanti/Ai-training-plan/issues/14) |
| 3 – Generative AI | Module 8: AI Evaluation & Benchmarking — Langfuse tracing plus rule checks and an LLM judge, in the Module 7 project. [Results](phase-3/module-7-multi-agent/eval_results.md) | 🚧 | [module-7-multi-agent](phase-3/module-7-multi-agent/) | [#15](https://github.com/yousefshanti/Ai-training-plan/issues/15) |
| Final Project | End-to-End Data Science Pipeline (Streamlit) | ⬜ | — | [#16](https://github.com/yousefshanti/Ai-training-plan/issues/16) |

✅ done · 🚧 in progress · ⬜ to do
