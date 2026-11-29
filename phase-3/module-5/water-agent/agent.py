"""Water utility monitoring agent (LangChain v1 `create_agent`) with a simple CLI chat loop.

Run:  python agent.py                 -> interactive chat
      python agent.py "your question" -> one answer and exit
"""
from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelFallbackMiddleware
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

from analysis import METER, TIME
from tools import TOOLS, _df

# نقرأ .env الموجود بجانب هذا الملف (المفتاح واسم المزود والنموذج)
load_dotenv(Path(__file__).parent / ".env")

# النموذج الافتراضي لكل مزود؛ يمكن تغييره من LLM_MODEL بدون تعديل الكود
DEFAULT_MODELS = {
    "groq": "openai/gpt-oss-120b",   # متاح بمفتاح Groq الحالي ويدعم tool calling
    "openai": "gpt-5-mini",          # shortcut: not verified (no OpenAI key yet), confirm the name when you get a key
    "gemini": "gemini-3.6-flash",    # جُرّب: يعمل بسرعة؛ 3.7 و3.8 كانا يتجاوزان المهلة (timeout)
}
KEY_VARS = {"groq": "GROQ_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GOOGLE_API_KEY"}
# اسم المزود كما تعرفه LangChain في init_chat_model (gemini اسمه هناك google_genai)
LANGCHAIN_PROVIDER = {"groq": "groq", "openai": "openai", "gemini": "google_genai"}

# التعليمات: الدور والقواعد وشكل التقرير فقط. وصف الأدوات موجود في docstrings ولا نكرره هنا
SYSTEM_PROMPT = """You are an analytics assistant for a water utility manager. You monitor, analyze and \
report on water system performance using the meter data available through your tools.

Rules:
1. Facts come only from tool results. Never guess, estimate or do arithmetic yourself (no adding, \
averaging or percentage math); quote the totals and percentages the tools return. If a number is not \
in a tool result, call a tool or say it is unavailable.
2. Dates: {data_scope} Relative dates are relative to the LAST day of data, not to today: "last week" \
means the 7 days ending on that day. A date without a year means the year of the data.
3. Describe direction exactly as the numbers show: a meter below its normal level did not "rise".
4. Before attributing a rise in demand to a leak, check the weather for those dates AND the 3 days \
before them, so you can compare. Hot, dry days can raise demand; rain lowers it. Weather explains a \
rise only if the day was clearly hotter/drier than the days before it. Otherwise say plainly \
"weather does not explain it". Never force a link; a warm day alone is not an explanation.
5. For every anomaly you discuss, give a likely cause and a concrete corrective action. Guidance: a flow \
spike without a pressure drop suggests a leak/burst downstream, unusual or unauthorized use, or a meter \
fault; a pressure drop without a flow rise suggests a pump trip, an upstream main/valve problem or a \
sensor fault. Present causes as hypotheses, not certainties.
6. If a tool returns an error, read its hint: fix the arguments and retry once, or explain the problem \
to the user (e.g. list the valid meters or the available date range). If weather is unavailable, \
continue without it and say so.
7. Mention any missing values that tools report as skipped.

Answer format: answer the question directly first, then end with a report using these headings \
(use "n/a" for sections that do not apply; keep it short for narrow questions):
## Summary
## Key metrics
## Anomalies
## Likely causes
## Recommendations
## Assumptions & limits
Always state in Assumptions & limits: the location is assumed (Ramallah, Palestine), leak volume and \
efficiency are estimates from a median baseline (no supply data), and the METER data looks synthetic \
(the weather data is real), so external factors such as weather may not explain the patterns."""


def _make_llm(provider: str, model: str | None, max_retries: int):
    """One chat model for a provider, with a clear message if the provider or its key is missing."""
    provider = provider.strip().lower()
    if provider not in DEFAULT_MODELS:
        raise SystemExit(f"Unknown provider '{provider}'. Use one of: {', '.join(DEFAULT_MODELS)}.")
    # نتحقق من المفتاح مبكرًا برسالة واضحة بدل خطأ غامض من المكتبة
    if not os.getenv(KEY_VARS[provider]):
        raise SystemExit(f"{KEY_VARS[provider]} is not set. Add it to .env (see .env.example).")
    # init_chat_model يختار الكلاس المناسب (ChatGoogleGenerativeAI / ChatGroq / ChatOpenAI): لا كود خاص بكل مزود
    # نماذج Gemini 3 تتجاهل temperature وتطبع تحذيرًا، لذلك نرسلها للمزودين الآخرين فقط
    extra = {} if provider == "gemini" else {"temperature": 0}
    return init_chat_model(model or DEFAULT_MODELS[provider], model_provider=LANGCHAIN_PROVIDER[provider],
                           max_retries=max_retries, **extra)


def build_agent(provider: str | None = None, model: str | None = None, checkpointer=None):
    """Create the agent. Provider/model come from args or LLM_PROVIDER / LLM_MODEL.
    Optional LLM_FALLBACK (a provider name) is tried automatically if the main model fails (e.g. quota)."""
    fallback = os.getenv("LLM_FALLBACK", "").strip().lower()
    # مع وجود بديل: محاولتان فقط ثم ننتقل إليه بدل انتظار طويل؛ بدونه: 6 محاولات (حد Groq 8000 توكن/دقيقة)
    llm = _make_llm(provider or os.getenv("LLM_PROVIDER", "gemini"), model or os.getenv("LLM_MODEL"),
                    max_retries=2 if fallback else 6)
    # ModelFallbackMiddleware من LangChain: إذا فشل النموذج الأساسي يعيد نفس الطلب على النموذج البديل
    middleware = [ModelFallbackMiddleware(_make_llm(fallback, None, max_retries=6))] if fallback else []
    return create_agent(model=llm, tools=TOOLS, system_prompt=system_prompt(),
                        middleware=middleware, checkpointer=checkpointer)


def system_prompt() -> str:
    # نحقن نطاق البيانات الفعلي من الملف (وليس نصًا ثابتًا) حتى لا يخمّن النموذج السنة أو "الأسبوع الأخير"
    try:
        df = _df()
        scope = (f"the data covers {df[TIME].min():%Y-%m-%d} to {df[TIME].max():%Y-%m-%d}, "
                 f"meters {', '.join(sorted(df[METER].unique()))}.")
    except Exception:                                  # إذا تعذر تحميل الملف تبقى الأدوات هي من تبلغ عن الخطأ
        scope = "check the available data range with a tool first."
    return SYSTEM_PROMPT.replace("{data_scope}", scope)


def ask(agent, question: str, thread_id: str | None = None) -> dict:
    """Run one question. Returns the final answer and the tool calls made (useful for the demo)."""
    # thread_id يربط الأسئلة ببعض في نفس المحادثة (يحتاج checkpointer)؛ recursion_limit يمنع الحلقات اللانهائية
    config = {"recursion_limit": 30, "configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
    result = agent.invoke({"messages": [{"role": "user", "content": question}]}, config=config)
    messages = result["messages"]
    # نجمع الأدوات التي استدعاها الوكيل في هذا السؤال فقط (بعد آخر رسالة من المستخدم)
    last_user = max(i for i, m in enumerate(messages) if m.type == "human")
    calls = [f"{c['name']}({c['args']})" for m in messages[last_user:] for c in getattr(m, "tool_calls", [])]
    # اسم النموذج الذي أجاب فعلًا (يتغير إذا عمل البديل LLM_FALLBACK)
    model = messages[-1].response_metadata.get("model_name") or messages[-1].response_metadata.get("model")
    return {"answer": messages[-1].text, "tool_calls": calls, "model": model}


def main() -> None:
    # InMemorySaver يحفظ المحادثة في الذاكرة حتى يتذكر الوكيل الأسئلة السابقة
    agent = build_agent(checkpointer=InMemorySaver())
    thread = str(uuid.uuid4())
    if len(sys.argv) > 1:                              # وضع السؤال الواحد من سطر الأوامر
        print(ask(agent, " ".join(sys.argv[1:]), thread)["answer"])
        return
    print("Water utility agent. Type a question, or 'exit' to quit.")
    while True:
        try:
            q = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in {"exit", "quit"}:
            break
        if not q:
            continue
        try:
            out = ask(agent, q, thread)
            print("\ntools:", ", ".join(out["tool_calls"]) or "none")
            print(f"\nagent> {out['answer']}")
        except Exception as e:                         # خطأ من النموذج أو الشبكة: نبلغ ونكمل المحادثة
            print(f"\n[error] {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
