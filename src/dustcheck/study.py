"""Plant known faults in real readings, choose the settings on one half of the year, and test them on the other."""

from dataclasses import dataclass

import numpy as np

from . import checks
from .checks import DAY, SHIFT, Settings
from .readings import Readings

FAULTS = ["stuck", "spike", "drift", "clock", "swapped"]
TUNED = ["stuck", "spike", "drift", "clock"]


@dataclass
class Window:
    station: int
    start: int
    pm10: np.ndarray
    pm25: np.ndarray
    peers: np.ndarray
    usual: float
    early: np.ndarray  # the same station 5.5 hours either side, used to plant a wrong clock
    late: np.ndarray


@dataclass
class Fault:
    kind: str
    size: float
    a: int
    b: int
    pm10: np.ndarray
    pm25: np.ndarray


def usual_gap(g: np.ndarray, start: int) -> float:
    """The station's median gap to its neighbours over the 14 days before the window. NaN if under 5 days of readings."""
    past = g[max(0, start - 14 * DAY) : start]
    past = past[~np.isnan(past)]
    return float(np.median(past)) if len(past) >= 5 * DAY else float("nan")


def cut(r: Readings, peers: list[np.ndarray], i: int, start: int, n: int) -> Window | None:
    x, y = r.values["pm10"][i], r.values["pm25"][i]
    if start < SHIFT or start + n + SHIFT > len(x):
        return None
    w = Window(i, start, x[start : start + n], y[start : start + n], peers[i][start : start + n], usual_gap(checks.gap(x, peers[i]), start),
               x[start - SHIFT : start + n - SHIFT], x[start + SHIFT : start + n + SHIFT])
    full = min((~np.isnan(v)).mean() for v in (w.pm10, w.pm25, w.peers))
    return w if full >= 0.8 and w.usual == w.usual else None


def sample(r: Readings, peers: list[np.ndarray], lo: int, hi: int, count: int, n: int, rng: np.random.Generator) -> list[Window]:
    out: list[Window] = []
    for _ in range(count * 60):
        w = cut(r, peers, int(rng.integers(len(r.stations))), int(rng.integers(lo, hi - n)), n)
        if w is not None and w.start + n + SHIFT <= hi:
            out.append(w)
            if len(out) == count:
                return out
    raise ValueError(f"only {len(out)} usable windows were found, {count} are needed")


def plant(w: Window, kind: str, rng: np.random.Generator) -> Fault:
    x, y, n = w.pm10.copy(), w.pm25.copy(), len(w.pm10)
    if kind == "clock":
        way = int(rng.integers(2))
        return Fault(kind, 5.5, 0, n, (w.late if way else w.early).copy(), y)
    if kind == "drift":
        size, up = float(rng.uniform(1.3, 3)), rng.integers(2)
        x[n // 2 :] = np.round(x[n // 2 :] * (size if up else 1 / size), 2)
        return Fault(kind, size, n // 2, n, x, y)
    whole = np.flatnonzero(~np.isnan(x[1:-1]) & ~np.isnan(x[:-2]) & ~np.isnan(x[2:])) + 1
    if kind == "spike":
        i, size = int(rng.choice(whole)), float(rng.uniform(1.5, 8))
        x[i] = min(999.99, round(float(np.nanmax(x[i - 1 : i + 2])) * size, 2))
        return Fault(kind, size, i, i + 1, x, y)
    long = int(rng.integers(4, 41))
    a = int(rng.choice(whole[whole < n - long]))
    if kind == "stuck":
        x[a : a + long] = x[a]
    elif kind == "swapped":
        x[a : a + long], y[a : a + long] = y[a : a + long].copy(), x[a : a + long].copy()
    else:
        raise ValueError(f"unknown fault {kind}")
    return Fault(kind, long / 4, a, a + long, x, y)


def strength(kind: str, x: np.ndarray, w: Window) -> float:
    """The strictest setting that would still flag this window. One pass gives the answer for every setting."""
    if kind == "stuck":
        return max((b - a for a, b in checks.stuck(x, 2)), default=0)
    if kind == "spike":
        side = np.maximum(x[:-2], x[2:])
        with np.errstate(all="ignore"):
            v = np.where((x[1:-1] - side > 50) & (side > 0), x[1:-1] / side, 0)
        return float(np.nanmax(v, initial=0))
    if kind == "clock":
        return checks.clock_score(x, w.peers)
    _, s = checks.drift_scores(x, w.peers, w.usual)
    with np.errstate(all="ignore"):
        s = np.where(np.isnan(s), 0, s)
        return float(np.exp(np.minimum(np.minimum(s[:-2], s[1:-1]), s[2:]).max()))


def flags(kind: str, score: np.ndarray, setting: float) -> np.ndarray:
    return score >= setting if kind == "stuck" else score > setting


def choose(windows: list[Window], cfg: dict) -> tuple[Settings, dict]:
    """For each check, the loosest setting that leaves at least 98% of untouched windows alone."""
    picked, tried = {}, {}
    for kind in TUNED:
        clean = np.array([strength(kind, w.pm10, w) for w in windows])
        rows = [(s, float(flags(kind, clean, s).mean())) for s in cfg["try"][kind]]
        fine = [s for s, rate in rows if rate <= cfg["max_false_rate"]]
        if not fine:
            raise ValueError(f"no {kind} setting keeps false alarms under {cfg['max_false_rate']:.0%}")
        picked[kind] = fine[-1]
        tried[kind] = [{"setting": s, "flagged": round(rate, 4)} for s, rate in rows]
    return Settings(**picked), tried


def overlaps(found: list[tuple[int, int]], f: Fault) -> bool:
    return any(a < f.b and b > f.a for a, b in found)


def examine(windows: list[Window], s: Settings, rng: np.random.Generator) -> dict:
    """Plant one fault of each kind in every window. A fault counts as caught only if the right check points at the right place."""
    out = {}
    before = [checks.check(w.pm10, w.pm25, w.peers, w.usual, s) for w in windows]
    for kind in FAULTS:
        rows = []
        for w in windows:
            f = plant(w, kind, rng)
            rows.append((f.size, overlaps(checks.check(f.pm10, f.pm25, w.peers, w.usual, s)[kind], f)))
        size, hit = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
        out[kind] = {"planted": len(rows), "caught": int(hit.sum()), "share": round(float(hit.mean()), 3),
                     "untouched_flagged": round(float(np.mean([bool(b[kind]) for b in before])), 4), "by_size": by_size(kind, size, hit)}
    out["any_untouched"] = round(float(np.mean([any(b.values()) for b in before])), 4)
    return out


BANDS = {"stuck": [1, 2, 4, 6, 10], "swapped": [1, 2, 4, 6, 10], "spike": [1.5, 2, 3, 5, 8], "drift": [1.3, 1.6, 2, 2.5, 3]}


def by_size(kind: str, size: np.ndarray, hit: np.ndarray) -> list[dict]:
    b = BANDS.get(kind)
    if b is None:
        return []
    rows = []
    for lo, hi in zip(b, b[1:], strict=False):
        m = (size >= lo) & ((size < hi) | ((hi == b[-1]) & (size == hi)))
        rows.append({"from": lo, "to": hi, "planted": int(m.sum()), "share": round(float(hit[m].mean()), 3) if m.any() else None})
    return rows


def run(r: Readings, peers: list[np.ndarray], cfg: dict) -> dict:
    rng, n, split = np.random.default_rng(cfg["seed"]), cfg["window_steps"], r.step(cfg["split"])
    first = sample(r, peers, 0, split, cfg["windows"], n, rng)
    second = sample(r, peers, split, len(r.times), cfg["windows"], n, rng)
    s, tried = choose(first, cfg)
    return {"settings": vars(s), "tried": tried, "early": examine(first, s, rng), "late": examine(second, s, rng)}
