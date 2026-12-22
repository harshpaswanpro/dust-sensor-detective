import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from dustcheck import daily, issues, readings, site, sun
from dustcheck.checks import Settings

ROOT = Path(__file__).parents[1]
SET = Settings(stuck=12, spike=2, drift=2, clock=0.05)


def test_sun_is_highest_near_noon_in_pune():
    t = pd.date_range("2026-03-21", periods=96, freq="15min")
    h = sun.height(t)
    assert 6.75 <= t[int(np.argmax(h))].hour + t[int(np.argmax(h))].minute / 60 <= 7.5  # UTC
    assert np.max(h) == pytest.approx(np.sin(np.radians(90 - 18.52)), abs=0.01)


def test_the_made_up_city_is_on_indian_time(made):
    assert sun.test_label(made[0])["median_hours"] == pytest.approx(5.5, abs=0.25)


def test_no_light_sensor_stops(frame, save):
    with pytest.raises(ValueError, match="sunlight"):
        sun.test_label(readings.load(save(frame.assign(sun=0.0))))


def test_daily_report_matches_pandas(made, cfg, frame):
    t = daily.table(made[2], cfg)
    want = frame.groupby(["station", frame.ts.dt.normalize()]).pm10.mean().round(1).to_numpy()
    assert np.allclose(t.pm10.to_numpy(float), want, atol=0.11)


def test_wrong_clock_moves_a_breach_to_the_next_day(cfg, save):
    t = pd.date_range("2026-01-01", periods=3 * 96, freq="15min")
    late = (t.normalize() == "2026-01-02") & (t.hour >= 19)
    d = pd.DataFrame({"station": "A", "ts": t, "pm10": np.where(late, 420.0, 40.0), "pm25": 10.0})
    v = daily.verdicts(daily.table(save(d), cfg))
    assert v["pm10"]["over"] == 1 and v["pm10"]["missed"] == 1 and v["pm10"]["false"] == 1
    assert v["pm25"]["changed"] == 0


def test_a_short_day_gets_no_verdict(cfg, save):
    t = pd.date_range("2026-01-01", periods=40, freq="15min")
    out = daily.table(save(pd.DataFrame({"station": "A", "ts": t, "pm10": 500.0, "pm25": 10.0})), cfg)
    assert out.pm10.isna().all() and out.pm10_over.isna().all()


def _edit(frame, save, change):
    d = frame.copy()
    change(d)
    r = readings.load(save(d))
    return issues.find(r, [r.peers(i) for i in range(len(r.stations))], SET)


def test_clean_city_has_an_empty_log(frame, save):
    assert _edit(frame, save, lambda d: None) == []


def test_log_names_the_fault(frame, save):
    def change(d):
        d.loc[5000:5019, "pm10"] = 55.5
        d.loc[6000:6000, "temp"] = -30.0
    got = _edit(frame, save, change)
    assert [(e.kind, e.station, e.hours) for e in got] == [("stuck", "Station A", 5.0), ("temperature", "Station A", 0.25)]


def test_ceiling_in_a_smoky_city_is_probably_real(frame, save):
    one = _edit(frame, save, lambda d: d.__setitem__("pm10", d.pm10.where(d.index != 5000, 950.0)))
    assert [e.verdict for e in one if e.kind == "limits"] == ["fault"]

    def smoke(d):
        d.loc[d.ts == d.ts[5000], "pm10"] = 950.0
    assert {e.verdict for e in _edit(frame, save, smoke) if e.kind == "limits"} == {"probably real"}


def test_spells_joins_close_parts():
    on = np.array([1, 0, 1, 0, 0, 0, 1], bool)
    assert issues.spells(on, 1) == [(0, 3), (6, 7)]


def test_packed_keeps_every_value():
    x = [1.25, np.nan, 3.5, 3.5]
    assert site.packed(x) == "125,_,225,0"


def test_page_is_whole_and_safe(tmp_path):
    out = tmp_path / "docs" / "index.html"
    site.write_page(out, {"x": "</script>"})
    text = out.read_text(encoding="utf-8")
    assert "\\u003c/script>" in text and "/*DATA*/" not in text
    assert "http://" not in text and "https://" not in text


def test_page_refuses_missing_numbers(tmp_path):
    with pytest.raises(ValueError):
        site.write_page(tmp_path / "x.html", {"x": float("nan")})


def test_published_results_come_from_the_real_file():
    found = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
    cfg = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))
    d = pd.read_parquet(ROOT / cfg["data"])
    assert found["data"]["readings"] == int(d.pm10.count() + d.pm25.count())
    assert found["days"] == daily.verdicts(daily.table(ROOT / cfg["data"], cfg))
    log = pd.read_csv(ROOT / "results" / "issues.csv")
    assert len(log) == sum(v["issues"] for v in found["totals"].values())
