"""Use the sun to find out what clock the readings are really on."""

import numpy as np
import pandas as pd

from .readings import Readings

LAT, LON = 18.52, 73.86  # Pune


def height(utc: pd.DatetimeIndex) -> np.ndarray:
    """Sine of the sun's height above the horizon in Pune. Good to about a quarter of a degree of the usual formula."""
    b = 2 * np.pi * (utc.day_of_year.to_numpy() - 81) / 364
    late = (9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)) / 60  # equation of time, hours
    tilt = np.radians(23.45) * np.sin(b)
    turn = np.radians(15 * (utc.hour.to_numpy() + utc.minute.to_numpy() / 60 + LON / 15 + late - 12))
    return np.sin(np.radians(LAT)) * np.sin(tilt) + np.cos(np.radians(LAT)) * np.cos(tilt) * np.cos(turn)


def by_quarter_hour(r: Readings, i: int) -> np.ndarray:
    """Median sunlight at each of the 96 quarter hours of the file's day."""
    s = r.values["sun"][i]
    s = s[: len(s) // 96 * 96].reshape(-1, 96)
    with np.errstate(all="ignore"):
        return np.where((~np.isnan(s)).sum(axis=0) >= 30, np.nanmedian(np.where(np.isnan(s).all(axis=0), 0, s), axis=0), np.nan)


GOOD_FIT = 0.85  # a sensor that cannot follow the sun this well at any offset is broken, and says nothing about the clock


def test_label(r: Readings) -> dict:
    """Slide the file's clock against the real sun in 15-minute steps, and see which offset from UTC fits best."""
    utc = pd.date_range("2026-03-21", periods=96, freq="15min")  # equinox: a fair average for the year
    true = np.maximum(height(utc), 0)
    rows = []
    for i, name in enumerate(r.stations):
        day = by_quarter_hour(r, i)
        if np.isnan(day).any() or day.max() < 100:
            continue
        fit = [float(np.corrcoef(np.roll(day, -k), true)[0, 1]) for k in range(-48, 48)]
        k = int(np.argmax(fit)) - 48
        if max(fit) < GOOD_FIT:
            continue
        rows.append({"station": name, "hours_ahead_of_utc": k / 4, "fit": round(max(fit), 3), "fit_if_utc": round(fit[48], 3)})
    if not rows:
        raise ValueError("no station has a working sunlight sensor")
    return {"stations": rows, "median_hours": float(np.median([x["hours_ahead_of_utc"] for x in rows]))}
