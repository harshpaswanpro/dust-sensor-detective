"""The checks. Each looks at one station for one window and returns the steps it objects to.

docs/index.html runs the same checks in the browser, so keep the two in step.
"""

from dataclasses import dataclass

import numpy as np

SHIFT = 22  # 5.5 hours, the gap between UTC and Indian time
DAY = 96
CEILING = 900  # these monitors stop at 1,000, and a real reading near it is rare enough to look at


@dataclass
class Settings:
    stuck: int
    spike: float
    drift: float
    clock: float


def runs(on: np.ndarray, least: int) -> list[tuple[int, int]]:
    """Start and end (not included) of each stretch of True that is at least this long."""
    edge = np.flatnonzero(np.diff(np.r_[0, on.astype(np.int8), 0]))
    return [(int(a), int(b)) for a, b in zip(edge[::2], edge[1::2], strict=True) if b - a >= least]


def stuck(x: np.ndarray, least: int) -> list[tuple[int, int]]:
    """The same number again and again. Real dust never holds still for hours."""
    same = np.r_[False, x[1:] == x[:-1]]
    return [(a - 1, b) for a, b in runs(same, least - 1)]


def swapped(pm10: np.ndarray, pm25: np.ndarray) -> list[tuple[int, int]]:
    """PM2.5 is part of PM10, so it cannot be the larger of the two."""
    with np.errstate(invalid="ignore"):
        return runs(pm25 > pm10, 2)


def limits(x: np.ndarray) -> list[tuple[int, int]]:
    with np.errstate(invalid="ignore"):
        return runs((x <= 0) | (x >= CEILING), 1)


def spike(x: np.ndarray, times: float) -> list[tuple[int, int]]:
    """One reading far above the ones just before and after it."""
    side = np.maximum(x[:-2], x[2:])
    with np.errstate(invalid="ignore"):
        hit = (x[1:-1] > times * side) & (x[1:-1] - side > 50)
    return [(int(i) + 1, int(i) + 2) for i in np.flatnonzero(hit)]


def gap(x: np.ndarray, peers: np.ndarray) -> np.ndarray:
    """How far a station is from its neighbours, as a log ratio."""
    with np.errstate(all="ignore"):
        g = np.log(x / peers)
    return np.where(np.isfinite(g), g, np.nan)


def drift_scores(x: np.ndarray, peers: np.ndarray, usual: float) -> tuple[np.ndarray, np.ndarray]:
    """Every hour: how far the last day sits from this station's usual gap."""
    g = gap(x, peers)
    at = np.arange(DAY, len(x) + 1, 4)
    out = np.full(len(at), np.nan)
    for k, end in enumerate(at):
        day = g[end - DAY : end]
        day = day[~np.isnan(day)]
        if len(day) >= DAY // 2:
            out[k] = abs(np.median(day) - usual)
    return at, out


def drift(x: np.ndarray, peers: np.ndarray, usual: float, times: float) -> list[tuple[int, int]]:
    at, s = drift_scores(x, peers, usual)
    with np.errstate(invalid="ignore"):
        return [(int(at[a]) - DAY, int(at[b - 1])) for a, b in runs(s > np.log(times), 3)]


def match(a: np.ndarray, b: np.ndarray) -> float:
    ok = ~(np.isnan(a) | np.isnan(b))
    if ok.sum() < DAY:
        return float("nan")
    a, b = a[ok] - a[ok].mean(), b[ok] - b[ok].mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else float("nan")


def clock_score(x: np.ndarray, peers: np.ndarray) -> float:
    """How much better this station matches its neighbours when moved 5.5 hours."""
    with np.errstate(all="ignore"):
        a, b = np.log(np.where(x > 0, x, np.nan)), np.log(np.where(peers > 0, peers, np.nan))
    now, early, late = match(a, b), match(a[SHIFT:], b[:-SHIFT]), match(a[:-SHIFT], b[SHIFT:])
    best = max((v for v in (early, late) if v == v), default=float("nan"))
    return best - now if best == best and now == now and best > 0.5 else 0.0


def clock(x: np.ndarray, peers: np.ndarray, better: float) -> list[tuple[int, int]]:
    return [(0, len(x))] if clock_score(x, peers) > better else []


def check(pm10: np.ndarray, pm25: np.ndarray, peers: np.ndarray, usual: float, s: Settings) -> dict[str, list[tuple[int, int]]]:
    return {
        "swapped": swapped(pm10, pm25),
        "stuck": stuck(pm10, s.stuck),
        "spike": spike(pm10, s.spike),
        "clock": clock(pm10, peers, s.clock),
        "drift": drift(pm10, peers, usual, s.drift),
    }
