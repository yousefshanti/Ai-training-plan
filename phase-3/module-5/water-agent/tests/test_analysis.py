import math

import pandas as pd
import pytest

import analysis as a


@pytest.fixture(scope="module")
def df():
    # البيانات الحقيقية تُحمّل مرة واحدة لكل الاختبارات
    return a.load_data()


@pytest.fixture
def gappy_csv(tmp_path, df):
    # نسخة من الملف مع قيم محذوفة: تدفق في ساعة شذوذ معروفة، ضغط، حجم، وتاريخ تالف
    raw = pd.read_csv(a.DATA_PATH)
    spike_row = raw.index[(raw[a.METER] == "METER_001") & (raw[a.TIME] == "2025-10-18 18:00:00")][0]
    raw.loc[spike_row, a.FLOW] = None
    raw.loc[[10, 11], a.PRESSURE] = None
    raw.loc[[20, 21, 22], a.VOLUME] = None
    raw.loc[30, a.TIME] = "not-a-date"
    path = tmp_path / "gappy.csv"
    raw.to_csv(path, index=False)
    return path


# ---------------------------------------------------------------- anomalies

def test_counts_per_meter_match_exploration(df):
    # الأعداد المتوقعة من مرحلة الاستكشاف (k=1.5)
    counts = a.detect_anomalies(df)["counts"]
    assert counts == {
        "METER_001": {"flow_spike": 12, "pressure_drop": 8, "both": 0},
        "METER_002": {"flow_spike": 12, "pressure_drop": 6, "both": 0},
        "METER_003": {"flow_spike": 18, "pressure_drop": 3, "both": 0},
    }


def test_thresholds_are_per_meter(df):
    # المستوى الطبيعي لـ METER_003 أعلى من حد METER_001، لذلك حد عام واحد سيعطي إنذارات كاذبة
    th = a.detect_anomalies(df)["thresholds"]
    m3_median = df.loc[df[a.METER] == "METER_003", a.FLOW].median()
    assert m3_median < th["METER_003"]["flow_upper_lps"]
    assert th["METER_003"]["flow_upper_lps"] > th["METER_001"]["flow_upper_lps"]


def test_higher_k_flags_fewer_events(df):
    assert a.detect_anomalies(df, k=3)["events_total"] < a.detect_anomalies(df, k=1.5)["events_total"]


def test_events_list_is_capped_and_sorted(df):
    r = a.detect_anomalies(df, max_items=5)
    assert r["events_shown"] == 5 and r["events_total"] > 5
    devs = [e["deviation_pct"] for e in r["events"]]
    assert devs == sorted(devs, reverse=True)


def test_baseline_uses_full_history_even_for_one_week(df):
    # الحدود لا تتغير عند تضييق الفترة
    full = a.detect_anomalies(df, "METER_003")["thresholds"]
    week = a.detect_anomalies(df, "METER_003", "2025-10-24", "2025-10-30")["thresholds"]
    assert full == week


@pytest.mark.parametrize("k", [0, -1])
def test_invalid_k(df, k):
    with pytest.raises(a.QueryError, match="threshold_k"):
        a.detect_anomalies(df, k=k)


# ---------------------------------------------------------------- metrics

def test_metric_formulas(df):
    m = a.calculate_metrics(df)
    totals = sum(v["total_demand_m3"] for v in m["per_meter"].values())
    assert math.isclose(totals, m["combined"]["total_demand_m3"], abs_tol=0.2)
    for v in m["per_meter"].values():
        expected = (v["total_demand_m3"] - v["leak_volume_m3"]) / v["total_demand_m3"] * 100
        assert math.isclose(v["efficiency_pct"], expected, abs_tol=0.01)
        assert 0 < v["leak_volume_m3"] < v["total_demand_m3"]
    assert m["combined"]["total_demand_m3"] == pytest.approx(df[a.VOLUME].sum(), abs=0.1)


def test_leak_counts_only_flow_spike_hours(df):
    # الحجم الزائد يجب أن يكون صفرًا في كل ساعة ليست flow_spike
    x, _ = a.label_anomalies(df)
    assert (x.loc[~x["type"].isin(["flow_spike", "both"]), "excess_volume_m3"] == 0).all()


# ---------------------------------------------------------------- input errors

def test_unknown_meter_lists_valid_ones(df):
    with pytest.raises(a.QueryError) as e:
        a.select(df, "METER_009")
    assert "METER_001, METER_002, METER_003" in e.value.hint


def test_meter_id_is_case_insensitive(df):
    rows, info = a.select(df, " meter_002 ")
    assert info["meters"] == ["METER_002"] and len(rows) == 720


def test_out_of_range_states_available_range(df):
    with pytest.raises(a.QueryError) as e:
        a.select(df, start_date="2025-11-01", end_date="2025-11-30")
    assert "2025-10-01 to 2025-10-30" in e.value.hint


def test_partial_range_is_clipped_with_note(df):
    rows, info = a.select(df, start_date="2025-10-29", end_date="2025-11-15")
    assert info["period"] == {"start": "2025-10-29", "end": "2025-10-30"}
    assert info["notes"] and len(rows) == 2 * 24 * 3


@pytest.mark.parametrize("kw", [{"start_date": "yesterday-ish"}, {"start_date": "2025-10-20", "end_date": "2025-10-10"}])
def test_bad_dates(df, kw):
    with pytest.raises(a.QueryError):
        a.select(df, **kw)


def test_end_date_is_inclusive(df):
    rows, _ = a.select(df, "METER_001", "2025-10-24", "2025-10-24")
    assert len(rows) == 24


# ---------------------------------------------------------------- missing data

def test_missing_values_are_skipped_and_reported(gappy_csv):
    g = a.load_data(gappy_csv)
    assert g.attrs["dropped_rows"] == 1                       # الصف ذو التاريخ التالف حُذف
    r = a.detect_anomalies(g)
    assert r["missing_values_skipped"] == {a.FLOW: 1, a.PRESSURE: 2, a.VOLUME: 3}
    assert r["counts"]["METER_001"]["flow_spike"] == 11       # الساعة التي حُذف تدفقها لم تُحسب
    m = a.calculate_metrics(g)
    assert not math.isnan(m["combined"]["total_demand_m3"])   # المجموع يتخطى NaN ولا يصبح NaN


def test_clean_data_reports_zero_missing(df):
    assert a.meter_summary(df)["missing_values_skipped"] == 0


def test_missing_file_and_columns(tmp_path):
    with pytest.raises(a.QueryError, match="not found"):
        a.load_data(tmp_path / "nope.csv")
    bad = tmp_path / "bad.csv"
    bad.write_text("DateTime,Meter_ID\n2025-10-01,METER_001\n")
    with pytest.raises(a.QueryError, match="missing columns"):
        a.load_data(bad)


# ---------------------------------------------------------------- summary

def test_summary_daily_list_only_for_short_periods(df):
    day = a.meter_summary(df, "METER_001", "2025-10-24", "2025-10-24")["per_meter"]["METER_001"]
    assert day["total_volume_m3"] == pytest.approx(113.7, abs=0.05)
    assert day["daily_volume"][0]["vs_normal_pct"] > 0
    month = a.meter_summary(df, "METER_001")["per_meter"]["METER_001"]
    assert "daily_volume" not in month and month["readings"] == 720
    # المجموع الكلي يساوي مجموع العدادات
    s = a.meter_summary(df, start_date="2025-10-24", end_date="2025-10-24")
    c = s["combined"]
    assert c["total_volume_m3"] == pytest.approx(sum(m["total_volume_m3"] for m in s["per_meter"].values()), abs=0.2)
    assert c["normal_volume_m3"] == pytest.approx(sum(m["normal_daily_volume_m3"] for m in s["per_meter"].values()), abs=0.2)
    assert c["vs_normal_pct"] == pytest.approx((c["total_volume_m3"] - c["normal_volume_m3"]) / c["normal_volume_m3"] * 100, abs=0.1)
