"""Load the readings onto one even 15-minute grid, one row per station."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

STEPS_A_DAY = 96
NEEDED = ["station", "city", "ts", "pm10", "pm25", "temp", "humidity", "sun"]


@dataclass
class Readings:
    times: pd.DatetimeIndex  # Indian time
    stations: list[str]
    cities: list[str]
    values: dict[str, np.ndarray]  # each is stations by times, NaN where missing

    def peers(self, i: int) -> np.ndarray:
        """Median PM10 of every other station at each moment."""
        with np.errstate(all="ignore"):
            others = np.delete(self.values["pm10"], i, axis=0)
            n = (~np.isnan(others)).sum(axis=0)
            return np.where(n >= 4, np.nanmedian(np.where(n >= 1, others, 0), axis=0), np.nan)

    def step(self, day: str) -> int:
        return int(self.times.searchsorted(pd.Timestamp(day)))


def load(path: Path) -> Readings:
    d = pd.read_parquet(path)
    missing = [c for c in NEEDED if c not in d.columns]
    if missing:
        raise ValueError(f"{path.name} has no column {', '.join(missing)}")
    if d.empty:
        raise ValueError(f"{path.name} has no rows")
    if d.duplicated(["station", "ts"]).any():
        raise ValueError(f"{path.name} has two readings for one station at one time")
    if (d.ts.dt.minute % 15 != 0).any():
        raise ValueError(f"{path.name} has times that are not on a 15-minute mark")
    times = pd.date_range(d.ts.min().normalize(), d.ts.max(), freq="15min")
    names = d.groupby("station").city.first()
    wide = {c: d.pivot(index="ts", columns="station", values=c).reindex(index=times, columns=names.index).to_numpy(float).T for c in NEEDED[3:]}
    return Readings(times, list(names.index), list(names), wide)
