"""Langfuse tracing (Module 8). Every agent, task, tool and LLM call becomes a span in one trace.

Without LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY, the crew runs normally and nothing is sent.
"""
from __future__ import annotations

import logging
import os

from langfuse import get_client


def enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"))


def start_tracing() -> bool:
    if not enabled():
        logging.getLogger("langfuse").setLevel(logging.ERROR)  # it warns on every call when it has no keys
        print("Langfuse tracing is off: LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are not set.")
        return False
    from openinference.instrumentation.crewai import CrewAIInstrumentor
    from openinference.instrumentation.google_genai import GoogleGenAIInstrumentor

    get_client()  # registers the exporter that the instrumentors send their spans to
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    GoogleGenAIInstrumentor().instrument()
    return True


def flush() -> None:
    if enabled():
        get_client().flush()
