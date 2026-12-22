"""Diwali night, 8 November 2026: which stations kept reporting while the smoke was at its worst?"""

import numpy as np

from .readings import Readings

NIGHT = "2026-11-08 20:00"
HOURS = 10


def silence(r: Readings) -> dict:
    n = HOURS * 4
    a = int(r.times.searchsorted(np.datetime64(NIGHT)))
    x = r.values["pm10"]
    night = np.isnan(x[:, a : a + n])
    before = np.stack([np.isnan(x[:, a - 96 * k : a - 96 * k + n]) for k in range(1, 8)])
    peak = np.nanmax(x[:, a : a + n], axis=1)
    return {"missing": round(float(night.mean()), 3), "usual": round(float(before.mean()), 3), "stations_with_gaps": int(night.any(axis=1).sum()),
            "over_900": int((peak >= 900).sum()), "median_peak": round(float(np.nanmedian(peak)), 0)}
