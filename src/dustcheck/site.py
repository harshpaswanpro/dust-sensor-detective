"""Write docs/index.html: one self-contained page where the readings blow around a building site."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import checks, study, sun
from .checks import Settings
from .issues import WHAT, Issue
from .readings import Readings

WEEK = ("2026-11-03", "2026-11-13")  # ten days around Diwali
SCENES, POSTS = 30, 6


def packed(x: np.ndarray, scale: int = 100) -> str:
    """Changes between readings as whole numbers. '_' means missing."""
    last, out = 0, []
    for v in np.round(np.asarray(x, float) * scale):
        if np.isnan(v):
            out.append("_")
        else:
            out.append(str(int(v) - last))
            last = int(v)
    return ",".join(out)


def replay(r: Readings) -> dict:
    a, b = r.step(WEEK[0]), r.step(WEEK[1])
    return {"start": WEEK[0], "minutes": 30, "stations": [
        {"name": n, "city": r.cities[i], "pm10": packed(r.values["pm10"][i, a:b:2], 1), "pm25": packed(r.values["pm25"][i, a:b:2], 1),
         "temp": packed(r.values["temp"][i, a:b:2], 1), "sun": packed(r.values["sun"][i, a:b:2], 1)} for i, n in enumerate(r.stations)]}


def stops(r: Readings) -> list[dict]:
    """A short guided walk. Every number in the text is read from the data."""
    a, b = r.step(WEEK[0]), r.step(WEEK[1])
    x, t = r.values["pm10"][:, a:b:2], r.values["temp"][:, a:b:2]

    def at(when: str) -> int:
        return (int(r.times.searchsorted(pd.Timestamp(when))) - a) // 2

    cold = np.unravel_index(np.nanargmin(t[:, : at("2026-11-08 18:00")]), (len(t), at("2026-11-08 18:00")))
    dusk, late = at("2026-11-08 18:00"), at("2026-11-09 06:00")
    night = x[:, dusk:late]
    top = np.unravel_index(np.nanargmax(night), night.shape)
    quiet = np.isnan(night).sum(axis=0)
    hush = int(np.argmax(quiet))
    gone = int(np.flatnonzero(np.isnan(night[:, hush]))[0])
    first, noon = at("2026-11-03 17:00"), at("2026-11-09 14:00")
    med = np.nanmedian(x, axis=0)
    others = np.nanmedian(np.delete(t[:, cold[1]], cold[0]))
    q = chr(0x2019)
    return [
        {"i": first, "post": 2, "name": "Fourteen real sensors",
         "text": f"Each post replays one of Pune{q}s official air stations. The dust around it follows its real PM10. "
                 f"The middle reading now is {med[first]:.0f}."},
        {"i": int(cold[1]), "post": int(cold[0]), "name": f"{t[cold]:.0f} °C in Pune?",
         "text": f"{r.stations[cold[0]]} says it is {t[cold]:.0f} °C. The other stations say about {others:.0f} °C. "
                 "This thermometer is broken, but the dust sensor beside it may still be fine."},
        {"i": dusk + 4, "post": 5, "name": "Diwali evening",
         "text": f"8 November, 8 pm. The middle reading was {med[dusk]:.0f} two hours ago. It is {med[dusk + 4]:.0f} now, and climbing."},
        {"i": dusk + hush, "post": gone, "name": "The sensors go quiet",
         "text": f"{quiet[hush]} of {len(x)} stations are sending nothing. An average made from the rest can make "
                 "the smokiest night look cleaner than it was."},
        {"i": dusk + int(top[1]), "post": int(top[0]), "name": "Fault, or real smoke?",
         "text": f"{r.stations[top[0]]} reads {night[top]:.0f}, as high as it can go. A simple checker calls that a fault. "
                 "But the whole city is smoky, so it is probably true."},
        {"i": noon, "post": 3, "name": "The next afternoon",
         "text": f"The middle reading is back to {med[noon]:.0f}. Now try to catch a faulty sensor yourself."},
    ]

def scenes(r: Readings, peers: list[np.ndarray], cfg: dict) -> list[dict]:
    """Six stations at the same time, one with a planted fault. All from the months the settings never saw."""
    rng, n, lo = np.random.default_rng(cfg["seed"] + 1), cfg["window_steps"], r.step(cfg["split"])
    out: list[dict] = []
    for _ in range(5000):
        start = int(rng.integers(lo // 4, (len(r.times) - n - checks.SHIFT) // 4)) * 4
        ws = [w for i in rng.permutation(len(r.stations)) if (w := study.cut(r, peers, int(i), start, n)) is not None][:POSTS]
        if len(ws) < POSTS:
            continue
        kind, liar = study.FAULTS[len(out) % len(study.FAULTS)], int(rng.integers(POSTS))
        f = study.plant(ws[liar], kind, rng)
        out.append({
            "start": r.times[start].isoformat(timespec="minutes"), "liar": liar, "kind": kind, "size": round(f.size, 2), "a": f.a, "b": f.b,
            "posts": [{"name": r.stations[w.station], "usual": round(w.usual, 4), "pm10": packed(f.pm10 if k == liar else w.pm10),
                       "pm25": packed(f.pm25 if k == liar else w.pm25), "peers": packed(w.peers)} for k, w in enumerate(ws)]})
        if len(out) == SCENES:
            return out
    raise ValueError("not enough moments with six working stations")


def sunlight(r: Readings, label: dict) -> dict:
    best = max(label["stations"], key=lambda s: s["fit"])
    day = sun.by_quarter_hour(r, r.stations.index(best["station"]))
    true = np.maximum(sun.height(pd.date_range("2026-03-21", periods=96, freq="15min")), 0)
    return {"station": best["station"], "sensor": [round(float(v), 1) for v in day], "true": [round(float(v), 4) for v in true]}


def page_data(r: Readings, peers: list[np.ndarray], cfg: dict, found: dict, log: list[Issue]) -> dict:
    names, kinds = r.stations, list(WHAT)
    rows = [[names.index(e.station), kinds.index(e.kind), e.start.isoformat(timespec="minutes"), e.hours, e.detail, int(e.verdict != "fault")] for e in log]
    return {
        "replay": replay(r), "stops": stops(r), "scenes": scenes(r, peers, cfg),
        "sunlight": sunlight(r, found["clock"]), "clock": found["clock"], "days": found["days"],
        "festival": found["festival"], "study": {k: found["study"][k] for k in ("settings", "early", "late")}, "try": cfg["try"], "totals": found["totals"],
        "readings": found["data"]["readings"], "what": WHAT, "stations": names,
        "issues": rows,
    }


def scene_scores(all_scenes: list[dict], s: Settings) -> list[list[dict]]:
    """What the checks say about each embedded window. Used to prove the browser gives the same answers."""
    def read(t: str) -> np.ndarray:
        v, out = 0, []
        for p in t.split(","):
            if p == "_":
                out.append(np.nan)
            else:
                v += int(p)
                out.append(v / 100)
        return np.array(out)

    return [[checks.check(read(p["pm10"]), read(p["pm25"]), read(p["peers"]), p["usual"], s) for p in sc["posts"]] for sc in all_scenes]


def write_page(out: Path, data: dict) -> None:
    template = Path(__file__).with_name("site.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("the page template has no single data slot")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
