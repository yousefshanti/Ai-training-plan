"""Pure pandas analysis for the water meter dataset (no LangChain here).

Every number the agent reports comes from a function in this file.
Functions return small, JSON-friendly dicts so tools.py can pass them to the LLM as-is.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

# مسار ملف البيانات الافتراضي (داخل مجلد data بجانب هذا الملف)
DATA_PATH = Path(__file__).parent / "data" / "water_meter_30days.csv"

# أسماء الأعمدة كما هي في الملف، نحفظها في ثوابت حتى لا نكررها كنصوص في كل مكان
TIME, METER = "DateTime", "Meter_ID"
FLOW, PRESSURE = "Flow_Rate(L/s)", "Pressure(bar)"
TEMP, VOLUME = "Water_Temperature(C)", "Water_Volume(m3)"
NUMERIC_COLS = [FLOW, PRESSURE, TEMP, VOLUME]

# معامل IQR الافتراضي: 1.5 هو حد Tukey الكلاسيكي للقيم الشاذة
DEFAULT_K = 1.5

# الافتراضات مكتوبة صراحة لأن الملف لا يحتوي عمود "مياه موردة" (supply)
METRIC_ASSUMPTIONS = [
    "total_demand_m3 = sum of Water_Volume over the period.",
    "leak_volume_m3 = sum over flow-spike hours of (volume - meter's median hourly volume), floored at 0.",
    "efficiency_pct = (total - leak) / total * 100. No supply/inflow data exists, so this is the share "
    "of volume that is not abnormal excess, not true non-revenue water.",
    "Pressure drops add no leak volume (they are flagged, not quantified).",
]


class QueryError(ValueError):
    """Bad user input (unknown meter, bad date...). Tools turn it into an {'error', 'hint'} dict."""

    def __init__(self, message: str, hint: str = ""):
        # نحفظ الرسالة والتلميح منفصلين حتى يعرف الوكيل ماذا يصحح
        super().__init__(message)
        self.message, self.hint = message, hint

    def to_dict(self) -> dict:
        return {"error": self.message, "hint": self.hint}


# ---------------------------------------------------------------- loading

@lru_cache(maxsize=4)
def _read_csv(path_str: str) -> pd.DataFrame:
    # نقرأ الملف مرة واحدة فقط لكل مسار (cache) لأن الأدوات تُستدعى كثيرًا
    path = Path(path_str)
    if not path.exists():
        raise QueryError(f"Data file not found: {path}", "Check the data/ folder.")
    df = pd.read_csv(path)
    # نتأكد أن الأعمدة المطلوبة موجودة قبل أي تحليل
    missing = [c for c in [TIME, METER, *NUMERIC_COLS] if c not in df.columns]
    if missing:
        raise QueryError(f"CSV is missing columns: {missing}", f"Found columns: {list(df.columns)}")
    # التاريخ والأرقام: أي قيمة غير صالحة تتحول إلى NaT/NaN بدل أن تُسقط البرنامج
    df[TIME] = pd.to_datetime(df[TIME], errors="coerce")
    for col in NUMERIC_COLS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    # توحيد أسماء العدادات (حروف كبيرة بدون مسافات)
    df[METER] = df[METER].astype("string").str.strip().str.upper()
    # صف بدون وقت أو بدون عداد لا يمكن استخدامه أبدًا، فنحذفه ونحفظ عدده
    bad = df[TIME].isna() | df[METER].isna()
    df = df.loc[~bad].sort_values([METER, TIME]).reset_index(drop=True)
    df.attrs["dropped_rows"] = int(bad.sum())
    return df


def load_data(path: str | Path | None = None) -> pd.DataFrame:
    """Load the meter CSV (cached). Pass `path` to use another file, e.g. a copy with missing values."""
    # نعيد نسخة حتى لا يعدّل أحد النسخة المحفوظة في الـ cache بالخطأ
    df = _read_csv(str(path or DATA_PATH))
    out = df.copy()
    out.attrs = dict(df.attrs)
    return out


# ---------------------------------------------------------------- filtering

def _parse_day(value: str, name: str) -> pd.Timestamp:
    # نحول النص إلى تاريخ ونأخذ بداية اليوم؛ أي صيغة خاطئة تصبح رسالة واضحة
    try:
        return pd.Timestamp(value).normalize()
    except (ValueError, TypeError):
        raise QueryError(f"Invalid {name} '{value}'.", "Use the format YYYY-MM-DD.") from None


def select(df: pd.DataFrame, meter_id: str | None = None,
           start_date: str | None = None, end_date: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Filter rows by meter and inclusive date range. Returns (rows, info) or raises QueryError."""
    valid = sorted(df[METER].unique())
    notes: list[str] = []

    # التحقق من العداد: إذا كان غير موجود نعيد قائمة العدادات الصحيحة
    if meter_id:
        meter_id = str(meter_id).strip().upper()
        if meter_id not in valid:
            raise QueryError(f"Unknown meter '{meter_id}'.", f"Valid meters: {', '.join(valid)}.")
        df = df[df[METER] == meter_id]

    # حدود البيانات المتاحة فعلًا
    data_first, data_last = df[TIME].min(), df[TIME].max()
    available = f"Available range: {data_first:%Y-%m-%d} to {data_last:%Y-%m-%d}."

    # إذا لم يحدد المستخدم تاريخًا نأخذ كامل الفترة
    start = _parse_day(start_date, "start_date") if start_date else data_first.normalize()
    end = _parse_day(end_date, "end_date") if end_date else data_last.normalize()
    if start > end:
        raise QueryError(f"start_date {start:%Y-%m-%d} is after end_date {end:%Y-%m-%d}.", available)

    # end_date شامل لليوم كله، لذلك نقارن بأقل من بداية اليوم التالي
    end_excl = end + pd.Timedelta(1, unit="D")   # صيغة unit صريحة لتجنب تحذير numpy 2.5
    if start > data_last or end_excl <= data_first:
        raise QueryError(f"No data for {start:%Y-%m-%d} to {end:%Y-%m-%d}.", available)
    # فترة متداخلة جزئيًا: نقصّها ونخبر الوكيل بذلك
    if start < data_first.normalize() or end > data_last.normalize():
        notes.append(f"Requested period is partly outside the data and was clipped. {available}")

    rows = df[(df[TIME] >= start) & (df[TIME] < end_excl)]
    info = {
        "period": {"start": f"{rows[TIME].min():%Y-%m-%d}", "end": f"{rows[TIME].max():%Y-%m-%d}"},
        "meters": sorted(rows[METER].unique()),
        "notes": notes,
    }
    return rows, info


def _missing_report(rows: pd.DataFrame) -> dict | int:
    # عدد القيم المفقودة لكل عمود (فقط الأعمدة التي فيها نقص) حتى يذكرها الوكيل في التقرير
    counts = {c: int(n) for c, n in rows[NUMERIC_COLS].isna().sum().items() if n}
    return counts or 0


# ---------------------------------------------------------------- anomalies

def meter_baselines(df: pd.DataFrame, k: float = DEFAULT_K) -> pd.DataFrame:
    """Per-meter normal levels and IQR fences, always from the meter's FULL history.

    Why IQR: the spikes themselves inflate mean/std (hiding smaller spikes); quartiles barely move,
    and no normal-distribution assumption is needed.
    """
    if not k or k <= 0:
        raise QueryError(f"threshold_k must be > 0, got {k}.", "Typical values: 1.5 (default) or 3 (only extreme).")
    # نحسب لكل عداد على حدة لأن لكل عداد مستوى طبيعي مختلف (METER_003 أعلى)
    g = df.groupby(METER)
    fq1, fq3 = g[FLOW].quantile(0.25), g[FLOW].quantile(0.75)
    pq1, pq3 = g[PRESSURE].quantile(0.25), g[PRESSURE].quantile(0.75)
    return pd.DataFrame({
        "flow_median": g[FLOW].median(),
        "flow_upper": fq3 + k * (fq3 - fq1),          # فوق هذا الحد = flow_spike
        "pressure_median": g[PRESSURE].median(),
        "pressure_lower": pq1 - k * (pq3 - pq1),      # تحت هذا الحد = pressure_drop
        "volume_median": g[VOLUME].median(),           # خط الأساس لحساب حجم التسرب
    })


def label_anomalies(df: pd.DataFrame, meter_id: str | None = None, start_date: str | None = None,
                    end_date: str | None = None, k: float = DEFAULT_K) -> tuple[pd.DataFrame, dict]:
    """Return the selected rows with baseline columns plus `type` ('', flow_spike, pressure_drop, both)
    and `excess_volume_m3`. Also used by the notebook for plots."""
    base = meter_baselines(df, k)                      # خط الأساس من كامل البيانات وليس من الفترة فقط
    rows, info = select(df, meter_id, start_date, end_date)
    x = rows.join(base, on=METER)

    # المقارنة مع NaN تعطي False، لذلك القيمة المفقودة لا تُحسب شذوذًا (تُتخطى وتُعدّ في التقرير)
    spike = x[FLOW] > x["flow_upper"]
    drop = x[PRESSURE] < x["pressure_lower"]
    x["type"] = np.select([spike & drop, spike, drop], ["both", "flow_spike", "pressure_drop"], default="")

    # الحجم الزائد عن الوسيط في ساعات ارتفاع التدفق فقط = تقدير التسرب
    excess = (x[VOLUME] - x["volume_median"]).clip(lower=0)
    x["excess_volume_m3"] = excess.where(spike, 0.0)
    info["missing_values_skipped"] = _missing_report(rows)
    return x, info


def detect_anomalies(df: pd.DataFrame, meter_id: str | None = None, start_date: str | None = None,
                     end_date: str | None = None, k: float = DEFAULT_K, max_items: int = 15) -> dict:
    """Counts per meter and type, plus the most severe events (capped list)."""
    x, info = label_anomalies(df, meter_id, start_date, end_date, k)
    ev = x[x["type"] != ""].copy()

    # شدة الحدث = نسبة الانحراف عن الوسيط (للتدفق للأعلى، وللضغط للأسفل)
    flow_dev = (ev[FLOW] - ev["flow_median"]) / ev["flow_median"]
    pres_dev = (ev["pressure_median"] - ev[PRESSURE]) / ev["pressure_median"]
    ev["deviation_pct"] = np.where(ev["type"] == "pressure_drop", pres_dev, flow_dev) * 100

    # عدد الأحداث لكل عداد ونوع (نضع صفرًا للأنواع غير الموجودة)
    counts = {m: {"flow_spike": 0, "pressure_drop": 0, "both": 0} for m in info["meters"]}
    for (m, t), n in ev.groupby([METER, "type"]).size().items():
        counts[m][t] = int(n)

    # نرسل للوكيل أشد الأحداث فقط (قائمة محدودة) وليس الجدول كاملًا
    max_items = max(1, int(max_items))
    top = ev.sort_values("deviation_pct", ascending=False).head(max_items)
    events = [{
        "time": f"{r[TIME]:%Y-%m-%d %H:%M}",
        "meter": r[METER],
        "type": r["type"],
        "flow_lps": round(r[FLOW], 2),
        "normal_flow_lps": round(r["flow_median"], 2),
        "pressure_bar": round(r[PRESSURE], 2),
        "normal_pressure_bar": round(r["pressure_median"], 2),
        "deviation_pct": round(r["deviation_pct"], 1),
    } for _, r in top.iterrows()]

    return {
        **info,
        "method": f"Per-meter IQR fences, k={k}: flow_spike if flow > Q3+k*IQR, "
                  f"pressure_drop if pressure < Q1-k*IQR (quartiles from each meter's full 30 days).",
        "thresholds": {m: {"flow_upper_lps": round(b.flow_upper, 2), "pressure_lower_bar": round(b.pressure_lower, 2)}
                       for m, b in meter_baselines(df, k).loc[info["meters"]].iterrows()},
        "counts": counts,
        "events_total": len(ev),
        "events_shown": len(events),
        "events_sorted_by": "deviation_pct (most severe first)",
        "events": events,
    }


# ---------------------------------------------------------------- metrics

def _metric_block(x: pd.DataFrame) -> dict:
    # الحسابات الثلاثة لمجموعة صفوف واحدة (عداد واحد أو كل العدادات)
    total = float(x[VOLUME].sum())                    # sum يتخطى NaN تلقائيًا
    leak = float(x["excess_volume_m3"].sum())
    return {
        "total_demand_m3": round(total, 1),
        "leak_volume_m3": round(leak, 1),
        "efficiency_pct": round((total - leak) / total * 100, 2) if total > 0 else None,
        "flow_spike_hours": int(x["type"].isin(["flow_spike", "both"]).sum()),
    }


def calculate_metrics(df: pd.DataFrame, meter_id: str | None = None, start_date: str | None = None,
                      end_date: str | None = None, k: float = DEFAULT_K) -> dict:
    """Total demand, estimated leak volume and efficiency, per meter and combined."""
    x, info = label_anomalies(df, meter_id, start_date, end_date, k)
    return {
        **info,
        "per_meter": {m: _metric_block(g) for m, g in x.groupby(METER)},
        "combined": _metric_block(x),
        "assumptions": METRIC_ASSUMPTIONS,
    }


# ---------------------------------------------------------------- summary

def meter_summary(df: pd.DataFrame, meter_id: str | None = None, start_date: str | None = None,
                  end_date: str | None = None) -> dict:
    """Compact stats per meter for a period, with daily volumes compared to the meter's normal day."""
    rows, info = select(df, meter_id, start_date, end_date)

    # الاستهلاك اليومي الطبيعي لكل عداد = وسيط مجموع الأيام عبر كامل البيانات
    all_daily = df.groupby([METER, df[TIME].dt.date])[VOLUME].sum()
    normal_day = all_daily.groupby(level=0).median()

    out = {}
    for m, g in rows.groupby(METER):
        daily = g.groupby(g[TIME].dt.date)[VOLUME].sum()
        base = float(normal_day[m])
        block = {
            "readings": len(g),
            "flow_lps": {"mean": round(g[FLOW].mean(), 2), "min": round(g[FLOW].min(), 2), "max": round(g[FLOW].max(), 2)},
            "pressure_bar": {"mean": round(g[PRESSURE].mean(), 2), "min": round(g[PRESSURE].min(), 2), "max": round(g[PRESSURE].max(), 2)},
            "water_temp_c_mean": round(g[TEMP].mean(), 2),
            "total_volume_m3": round(float(g[VOLUME].sum()), 1),
            "normal_daily_volume_m3": round(base, 1),
            "highest_day": {"date": str(daily.idxmax()), "volume_m3": round(float(daily.max()), 1)},
        }
        # للفترات القصيرة (أسبوع أو أقل) نعرض كل يوم مع نسبة الفرق عن اليوم الطبيعي
        if len(daily) <= 7:
            block["daily_volume"] = [{"date": str(d), "volume_m3": round(float(v), 1),
                                      "vs_normal_pct": round((v - base) / base * 100, 1)} for d, v in daily.items()]
        out[m] = block

    # المجموع الكلي والطبيعي المتوقع محسوبان هنا حتى لا يجمع النموذج الأرقام بنفسه
    total = float(rows[VOLUME].sum())
    expected = float(sum(normal_day[m] * g[TIME].dt.date.nunique() for m, g in rows.groupby(METER)))
    combined = {"total_volume_m3": round(total, 1), "normal_volume_m3": round(expected, 1),
                "vs_normal_pct": round((total - expected) / expected * 100, 1)}
    return {**info, "per_meter": out, "combined": combined, "missing_values_skipped": _missing_report(rows)}
