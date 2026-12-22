import numpy as np
import pandas as pd
import pytest

from dustcheck import readings, sun

NAMES = [f"Station {c}" for c in "ABCDEFGH"]


def city(days: int = 150, seed: int = 3) -> pd.DataFrame:
    """Eight made-up stations that share the same city air, each with its own level and noise."""
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-01-01", periods=days * 96, freq="15min")
    hour = t.hour + t.minute / 60
    slow = np.cumsum(rng.normal(0, 0.02, len(t)))
    air = 80 * np.exp(0.5 * np.sin((hour - 3) / 24 * 2 * np.pi) + 0.3 * np.sin(np.arange(len(t)) / 700) + 0.2 * (slow - slow.mean()) / slow.std())
    light = np.round(np.maximum(0, sun.height(t - pd.Timedelta(hours=5.5))) * 900, 1)
    parts = []
    for k, n in enumerate(NAMES):
        pm10 = np.round(air * (0.7 + 0.1 * k) * np.exp(rng.normal(0, 0.05, len(t))), 2)
        parts.append(pd.DataFrame({"station": n, "city": "Pune", "ts": t, "pm10": pm10, "pm25": np.round(pm10 * 0.4, 2), "temp": 25.0, "humidity": 60.0,
                                   "sun": light}))
    return pd.concat(parts, ignore_index=True)


@pytest.fixture(scope="session")
def frame() -> pd.DataFrame:
    return city()


@pytest.fixture()
def save(tmp_path):
    def go(d: pd.DataFrame):
        path = tmp_path / "x.parquet"
        d.to_parquet(path, index=False)
        return path
    return go


@pytest.fixture(scope="session")
def made(frame, tmp_path_factory):
    path = tmp_path_factory.mktemp("d") / "city.parquet"
    frame.to_parquet(path, index=False)
    r = readings.load(path)
    return r, [r.peers(i) for i in range(len(r.stations))], path


@pytest.fixture(scope="session")
def cfg() -> dict:
    return {"split": "2026-03-20", "window_steps": 384, "windows": 60, "seed": 1, "max_false_rate": 0.02, "label_offset_hours": 5.5, "day_needs": 64,
            "limits": {"pm10": 100, "pm25": 60},
            "try": {"stuck": [24, 12, 6], "spike": [5, 3, 2], "drift": [3, 2, 1.6], "clock": [0.4, 0.2, 0.1]}}
