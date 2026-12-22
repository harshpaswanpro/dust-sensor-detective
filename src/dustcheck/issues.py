"""Go through the whole year and write down every problem, the way a tester would log it."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import checks, sun
from .checks import DAY, Settings
from .readings import Readings
from .study import usual_gap

WHAT = {
    "missing": "No PM10 reading",
    "stuck": "PM10 repeats one value",
    "limits": "PM10 at or below zero, or near the sensor's ceiling",
    "swapped": "PM2.5 is higher than PM10",
    "spike": "One PM10 reading far above both neighbours",
    "drift": "PM10 has moved away from its usual gap to nearby stations",
    "clock": "PM10 matches nearby stations better when moved 5.5 hours",
    "temperature": "Temperature outside 2 to 48 °C",
    "humidity": "Humidity outside 1 to 100%",
    "sunlight": "Sunlight reported at night",
}


SMOKY = 300  # µg/m³ at the other stations: far past the 100 limit, so the whole city is affected


@dataclass
class Issue:
    station: str
    kind: str
    start: pd.Timestamp
    hours: float
    detail: str
    verdict: str = "fault"


def spells(on: np.ndarray, join: int) -> list[tuple[int, int]]:
    """Stretches of True, joined when the break between them is short, so one broken sensor is one entry."""
    out: list[tuple[int, int]] = []
    for a, b in checks.runs(on, 1):
        if out and a - out[-1][1] <= join:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def moving(r: Readings, peers: np.ndarray, i: int, s: Settings) -> dict[str, np.ndarray]:
    """Drift and clock need neighbours, so look through 4-day windows that start every 3 days."""
    x, n = r.values["pm10"][i], 4 * DAY
    g = checks.gap(x, peers)
    hit = {"drift": np.zeros(len(x), bool), "clock": np.zeros(len(x), bool)}
    for a in range(0, len(x) - n + 1, 3 * DAY):
        w, p, usual = x[a : a + n], peers[a : a + n], usual_gap(g, a)
        if usual == usual:
            for lo, hi in checks.drift(w, p, usual, s.drift):
                hit["drift"][a + lo : a + hi] = True
        if (~np.isnan(w)).mean() >= 0.8:
            for lo, hi in checks.clock(w, p, s.clock):
                hit["clock"][a + lo : a + hi] = True
    return hit


def find(r: Readings, peers: list[np.ndarray], s: Settings) -> list[Issue]:
    dark = sun.height(r.times - pd.Timedelta(hours=5.5)) < -0.1
    out: list[Issue] = []
    for i, name in enumerate(r.stations):
        v = {k: grid[i] for k, grid in r.values.items()}
        x = v["pm10"]

        def add(kind: str, parts: list[tuple[int, int]], note, station: str = name) -> None:
            for lo, hi in parts:
                out.append(Issue(station, kind, r.times[lo], (hi - lo) / 4, note(lo, hi)))

        def spread(c: str, unit: str, seen: dict = v):
            def note(a: int, b: int) -> str:
                part = seen[c][a:b]
                return f"{np.nanmin(part):g} to {np.nanmax(part):g} {unit}"
            return note

        with np.errstate(invalid="ignore"):
            add("missing", checks.runs(np.isnan(x), 8), lambda a, b: f"{b - a} readings missing")
            add("stuck", checks.stuck(x, s.stuck), lambda a, b, x=x: f"{x[a]:g} µg/m³, {b - a} times in a row")
            add("limits", checks.limits(x), spread("pm10", "µg/m³"))
            for e in out:
                # A sensor at its ceiling while the rest of the city is smoky is probably telling the truth.
                if e.kind == "limits" and e.station == name:
                    at = r.times.get_loc(e.start)
                    near = np.nan_to_num(np.nanmedian(np.r_[peers[i][at : at + int(e.hours * 4)], np.nan]))
                    if near >= SMOKY and x[at] > 0:
                        e.verdict = "probably real"
                        e.detail += f", others at {near:.0f}"
            add("swapped", checks.swapped(x, v["pm25"]), lambda a, b, v=v: f"PM2.5 {v['pm25'][a]:g}, PM10 {v['pm10'][a]:g} µg/m³")
            add("spike", checks.spike(x, s.spike), lambda a, b, x=x: f"{x[a - 1]:g}, then {x[a]:g}, then {x[b]:g} µg/m³")
            for kind, on in moving(r, peers[i], i, s).items():
                add(kind, spells(on, DAY), lambda a, b: f"for about {(b - a) / DAY:.1f} days")
            add("temperature", spells((v["temp"] < 2) | (v["temp"] > 48), DAY), spread("temp", "°C"))
            add("humidity", spells((v["humidity"] < 1) | (v["humidity"] > 100), DAY), spread("humidity", "%"))
            add("sunlight", spells(dark & (v["sun"] > 20), DAY), spread("sun", "W/m²"))
    return sorted(out, key=lambda e: (e.start, e.station, e.kind))


def totals(found: list[Issue]) -> dict:
    out = {}
    for k in WHAT:
        rows = [e for e in found if e.kind == k]
        out[k] = {"issues": len(rows), "hours": round(sum(e.hours for e in rows), 1), "stations": len({e.station for e in rows})}
    return out
