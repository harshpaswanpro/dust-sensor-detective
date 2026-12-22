"""Three charts for the README."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .readings import Readings  # noqa: E402
from .study import FAULTS  # noqa: E402

INK, SOFT, HOT, COOL = "#1d2126", "#6b7280", "#c2410c", "#0f6e84"
NAMES = {"stuck": "Stuck on one value", "spike": "Single spike", "drift": "Slow drift", "clock": "Clock off by 5.5 h", "swapped": "PM2.5 and PM10 swapped"}


def _frame(title: str, size=(9, 4.4)):
    fig, ax = plt.subplots(figsize=size, dpi=130)
    ax.set_title(title, loc="left", color=INK, fontsize=13, fontweight="bold", pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=SOFT)
    return fig, ax


def draw(r: Readings, found: dict, sunlight: dict, out: Path) -> None:
    out.mkdir(exist_ok=True)
    late = found["study"]["late"]
    fig, ax = _frame("Planted faults caught, July to December")
    for y, k in enumerate(reversed(FAULTS)):
        v = late[k]["share"] * 100
        ax.barh(y, v, color=COOL if v >= 70 else HOT, height=0.58)
        ax.text(v + 1.5, y, f"{v:.0f}%", va="center", color=INK, fontsize=11)
    ax.set_yticks(range(len(FAULTS)), [NAMES[k] for k in reversed(FAULTS)], color=INK, fontsize=11)
    ax.set_xlim(0, 112)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "caught.png")
    plt.close(fig)

    fig, ax = _frame("The sun shows the clock label is wrong")
    h = np.arange(96) / 4
    true, seen = np.array(sunlight["true"]), np.array(sunlight["sensor"])
    ax.plot(h, true / true.max() * 100, color=SOFT, lw=2, ls="--")
    ax.plot(h, seen / seen.max() * 100, color=HOT, lw=2.4)
    ax.text(6.2, 104, "Real sun, in UTC", color=SOFT, ha="center", fontsize=11)
    ax.text(14.4, 104, f"{sunlight['station']} light sensor, labelled UTC", color=HOT, ha="center", fontsize=11)
    ax.set(xlim=(0, 24), ylim=(-3, 114), xlabel="Hour of the day in the file", ylabel="Share of midday peak, %")
    ax.set_xticks(range(0, 25, 3))
    fig.tight_layout()
    fig.savefig(out / "clock.png")
    plt.close(fig)

    a, b = r.step("2026-11-08") + 48, r.step("2026-11-09") + 48
    x = r.values["pm10"][:, a:b]
    fig, (top, low) = plt.subplots(2, 1, figsize=(9, 5.2), dpi=130, sharex=True, height_ratios=[2, 1])
    top.set_title("Diwali night: the sensors fell silent as the smoke rose", loc="left", color=INK, fontsize=13, fontweight="bold", pad=12)
    t = np.arange(b - a) / 4
    top.plot(t, np.nanmedian(x, axis=0), color=HOT, lw=2.4)
    top.set_ylabel("Median PM10, µg/m³")
    low.fill_between(t, np.isnan(x).sum(axis=0), color=COOL, step="mid", lw=0)
    low.set_ylabel("Stations silent")
    low.set_ylim(0, len(x))
    low.set_xticks(range(0, 25, 3), [f"{(12 + k) % 24}:00" for k in range(0, 25, 3)])
    for ax in (top, low):
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(colors=SOFT)
        ax.margins(x=0)
    fig.tight_layout()
    fig.savefig(out / "diwali.png")
    plt.close(fig)
