"""LangChain tools: thin @tool wrappers around analysis.py, plus the Open-Meteo weather tool.

Every tool returns a compact JSON string and NEVER raises: errors come back as
{"error": ..., "hint": ...} so the agent can correct itself or continue.
"""
from __future__ import annotations

import functools
import json
import os

import requests
from langchain.tools import tool

import analysis as a

# الموقع مفترض لأن البيانات لا تحتوي أي موقع: رام الله، فلسطين
LOCATION = {"name": "Ramallah, Palestine (assumed: the dataset has no location)", "latitude": 31.90, "longitude": 35.20}
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
WEATHER_TIMEOUT_S = 10          # مهلة الطلب: بعدها نكمل بدون طقس بدل أن يتجمد الوكيل
MAX_WEATHER_DAYS = 92           # حد أعلى حتى لا يرسل الوكيل طلبًا ضخمًا

# رسالة موحدة عند فشل الطقس: تخبر الوكيل أن يكمل التحليل بدونه
NO_WEATHER_HINT = "Continue the analysis without weather data and state this limitation in the report."


def _json(obj: dict) -> str:
    # JSON مضغوط بدون مسافات زائدة لتوفير التوكنات
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)


def _safe(fn):
    """Turn any exception into a structured error so a tool can never crash the agent."""
    @functools.wraps(fn)        # wraps يحافظ على التوقيع والـ docstring التي يقرأها @tool
    def wrapper(*args, **kwargs):
        try:
            return _json(fn(*args, **kwargs))
        except a.QueryError as e:                       # خطأ مدخلات متوقع (عداد/تاريخ)
            return _json(e.to_dict())
        except Exception as e:                          # أي خطأ غير متوقع: نبلغ عنه ولا ننهار
            return _json({"error": f"Internal error in {fn.__name__}: {type(e).__name__}: {e}",
                          "hint": "Try different arguments, or continue without this result."})
    return wrapper


def _df():
    # يمكن تغيير ملف البيانات من متغير بيئة (مفيد لاختبار نسخة فيها قيم مفقودة)
    return a.load_data(os.getenv("WATER_DATA_PATH") or None)


# ---------------------------------------------------------------- data tools

@tool(parse_docstring=True)
@_safe
def get_meter_data(meter_id: str | None = None, start_date: str | None = None, end_date: str | None = None) -> dict:
    """Summarize meter readings for a period: flow, pressure, water temperature and volume statistics.

    Use it to see how much water a meter used, compare a day with the meter's normal day
    (periods of 7 days or less include each day's volume and % vs normal), or check what data exists.
    Returns a summary, never raw rows.

    Args:
        meter_id: Meter to summarize, e.g. "METER_001". Omit for all meters.
        start_date: First day, inclusive, format YYYY-MM-DD. Omit to start at the beginning of the data.
        end_date: Last day, inclusive, format YYYY-MM-DD. Omit to go to the end of the data.
    """
    return a.meter_summary(_df(), meter_id, start_date, end_date)


@tool(parse_docstring=True)
@_safe
def detect_anomalies(meter_id: str | None = None, start_date: str | None = None, end_date: str | None = None,
                     threshold_k: float = a.DEFAULT_K, max_items: int = 15) -> dict:
    """Find abnormal hours: flow spikes (possible leak or burst) and pressure drops (possible pipe/pump issue).

    Uses per-meter IQR fences, so each meter is judged against its own normal level.
    Returns counts per meter and type ('flow_spike', 'pressure_drop', 'both') and the most severe events.

    Args:
        meter_id: Meter to check, e.g. "METER_003". Omit for all meters.
        start_date: First day, inclusive, format YYYY-MM-DD. Omit for the start of the data.
        end_date: Last day, inclusive, format YYYY-MM-DD. Omit for the end of the data.
        threshold_k: IQR multiplier. 1.5 = standard (default), 3 = only extreme events.
        max_items: Maximum number of individual events to list (counts always cover all events).
    """
    return a.detect_anomalies(_df(), meter_id, start_date, end_date, threshold_k, max_items)


@tool(parse_docstring=True)
@_safe
def calculate_metrics(meter_id: str | None = None, start_date: str | None = None, end_date: str | None = None) -> dict:
    """Calculate key performance metrics: total demand (m3), estimated leak volume (m3) and efficiency (%).

    Use it for efficiency comparisons between meters or periods, and for the key-metrics part of a report.
    The result includes the assumptions behind each formula; mention them when reporting.

    Args:
        meter_id: Meter to measure, e.g. "METER_002". Omit for all meters (per meter + combined).
        start_date: First day, inclusive, format YYYY-MM-DD. Omit for the start of the data.
        end_date: Last day, inclusive, format YYYY-MM-DD. Omit for the end of the data.
    """
    return a.calculate_metrics(_df(), meter_id, start_date, end_date)


# ---------------------------------------------------------------- weather

def fetch_weather(start_date: str, end_date: str) -> dict:
    """Plain function (no LangChain) so tests can mock the network."""
    # نتحقق من التواريخ بنفس دالة analysis حتى تكون الرسائل موحدة
    start, end = a._parse_day(start_date, "start_date"), a._parse_day(end_date, "end_date")
    if start > end:
        raise a.QueryError("start_date is after end_date.", "Swap the dates.")
    if (end - start).days + 1 > MAX_WEATHER_DAYS:
        raise a.QueryError(f"Period too long for weather (max {MAX_WEATHER_DAYS} days).", "Ask for a shorter period.")

    params = {
        "latitude": LOCATION["latitude"], "longitude": LOCATION["longitude"],
        "start_date": f"{start:%Y-%m-%d}", "end_date": f"{end:%Y-%m-%d}",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Asia/Jerusalem",
    }
    # كل أنواع فشل الشبكة تتحول إلى رسالة واضحة ويكمل الوكيل بدون طقس
    try:
        resp = requests.get(WEATHER_URL, params=params, timeout=WEATHER_TIMEOUT_S)
    except requests.Timeout:
        return {"error": f"Weather API timed out after {WEATHER_TIMEOUT_S}s.", "hint": NO_WEATHER_HINT}
    except requests.RequestException as e:
        return {"error": f"Weather API unreachable: {type(e).__name__}.", "hint": NO_WEATHER_HINT}
    if resp.status_code != 200:
        try:
            reason = resp.json().get("reason", "")      # Open-Meteo يشرح سبب الرفض في حقل reason
        except ValueError:
            reason = ""
        return {"error": f"Weather API returned HTTP {resp.status_code}. {reason}".strip(), "hint": NO_WEATHER_HINT}

    try:
        daily = resp.json()["daily"]
        rows = list(zip(daily["time"], daily["temperature_2m_max"], daily["temperature_2m_min"], daily["precipitation_sum"]))
    except (ValueError, KeyError, TypeError):
        return {"error": "Weather API returned an unexpected format.", "hint": NO_WEATHER_HINT}

    # الأيام التي فيها قيم مفقودة نتخطاها ونذكر عددها
    complete = [r for r in rows if None not in r]
    if not complete:
        return {"error": "Weather API returned no usable values for this period.", "hint": NO_WEATHER_HINT}
    hottest = max(complete, key=lambda r: r[1])
    return {
        "location": LOCATION["name"],
        "period": {"start": params["start_date"], "end": params["end_date"]},
        "daily": [{"date": d, "t_max_c": tmax, "t_min_c": tmin, "rain_mm": rain} for d, tmax, tmin, rain in complete],
        "summary": {
            "mean_t_max_c": round(sum(r[1] for r in complete) / len(complete), 1),
            "hottest_day": {"date": hottest[0], "t_max_c": hottest[1]},
            "total_rain_mm": round(sum(r[3] for r in complete), 1),
            "rainy_days": sum(r[3] > 0.5 for r in complete),
        },
        "days_missing_skipped": len(rows) - len(complete),
    }


@tool(parse_docstring=True)
@_safe
def get_weather(start_date: str, end_date: str) -> dict:
    """Get historical daily weather (max/min temperature, rain) for the utility's area.

    Use it before blaming a demand rise on a leak: hot, dry days raise demand; rain lowers it.
    Location is assumed (Ramallah, Palestine) because the data has no location. If the API fails,
    the result is an error and the analysis should continue without weather.

    Args:
        start_date: First day, inclusive, format YYYY-MM-DD.
        end_date: Last day, inclusive, format YYYY-MM-DD. Use the same day as start_date for one day.
    """
    return fetch_weather(start_date, end_date)


# القائمة التي يستلمها الوكيل
TOOLS = [get_meter_data, detect_anomalies, calculate_metrics, get_weather]
