import json
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import requests

import analysis as a
import tools as t


def call(tool, **kwargs) -> dict:
    # الأدوات تعيد نص JSON؛ نحوله إلى dict للفحص
    return json.loads(tool.invoke(kwargs))


def fake_response(status=200, payload=None):
    # استجابة وهمية بدل الاتصال الحقيقي بالإنترنت
    resp = MagicMock(status_code=status)
    resp.json.return_value = payload
    return resp


GOOD = {"daily": {"time": ["2025-10-23", "2025-10-24"], "temperature_2m_max": [30.6, None],
                  "temperature_2m_min": [17.7, 15.7], "precipitation_sum": [0.0, 0.0]}}


# ---------------------------------------------------------------- weather failures (mocked)

@pytest.mark.parametrize("exc, text", [
    (requests.Timeout(), "timed out"),
    (requests.ConnectionError(), "unreachable"),
])
def test_weather_network_failure_returns_clear_message(exc, text):
    with patch("tools.requests.get", side_effect=exc):
        r = call(t.get_weather, start_date="2025-10-24", end_date="2025-10-24")
    assert text in r["error"] and "without weather" in r["hint"]


def test_weather_http_error_includes_reason():
    with patch("tools.requests.get", return_value=fake_response(400, {"reason": "bad date"})):
        r = call(t.get_weather, start_date="2025-10-24", end_date="2025-10-24")
    assert "HTTP 400" in r["error"] and "bad date" in r["error"]


def test_weather_unexpected_format():
    with patch("tools.requests.get", return_value=fake_response(200, {"nope": 1})):
        assert "unexpected format" in call(t.get_weather, start_date="2025-10-24", end_date="2025-10-24")["error"]


def test_weather_skips_days_with_missing_values():
    with patch("tools.requests.get", return_value=fake_response(200, GOOD)):
        r = call(t.get_weather, start_date="2025-10-23", end_date="2025-10-24")
    assert r["days_missing_skipped"] == 1 and len(r["daily"]) == 1
    assert "assumed" in r["location"]


def test_weather_validates_dates_before_calling_api():
    with patch("tools.requests.get") as get:
        assert "error" in call(t.get_weather, start_date="2025-10-30", end_date="2025-10-01")
        assert "error" in call(t.get_weather, start_date="2025-01-01", end_date="2025-12-31")
    get.assert_not_called()


# ---------------------------------------------------------------- tools never crash

def test_unexpected_exception_becomes_error_dict():
    with patch("tools.a.meter_summary", side_effect=RuntimeError("boom")):
        r = call(t.get_meter_data)
    assert "Internal error" in r["error"] and "boom" in r["error"]


def test_input_errors_come_back_as_hints():
    assert "METER_001" in call(t.detect_anomalies, meter_id="METER_009")["hint"]
    assert "2025-10-30" in call(t.calculate_metrics, start_date="2025-11-01")["hint"]


def test_tool_schemas_have_arg_descriptions():
    # وصف المعاملات هو الواجهة التي يقرأها النموذج، لذلك يجب ألا يكون فارغًا
    for tool in t.TOOLS:
        assert tool.description
        assert all(spec.get("description") for spec in tool.args.values()), tool.name


# ---------------------------------------------------------------- CSV copy with missing values

def test_tools_on_csv_with_missing_values(tmp_path, monkeypatch):
    raw = pd.read_csv(a.DATA_PATH)
    raw.loc[::50, a.VOLUME] = None                     # نحذف كل قيمة رقم 50 من الحجم
    path = tmp_path / "gappy.csv"
    raw.to_csv(path, index=False)
    monkeypatch.setenv("WATER_DATA_PATH", str(path))

    m = call(t.calculate_metrics)
    assert m["missing_values_skipped"] == {a.VOLUME: len(raw[::50])}
    assert m["combined"]["total_demand_m3"] > 0
    assert call(t.get_meter_data, meter_id="METER_002")["per_meter"]["METER_002"]["readings"] == 720
