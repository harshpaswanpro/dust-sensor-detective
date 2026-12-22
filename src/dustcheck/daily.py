"""Run daily.sql and count how many verdicts change when the clock label is trusted."""

from pathlib import Path

import duckdb
import pandas as pd


def table(path: Path, cfg: dict) -> pd.DataFrame:
    sql = Path(__file__).with_name("daily.sql").read_text(encoding="utf-8")
    with duckdb.connect() as c:
        return c.execute(sql, {"path": str(path), "minutes": int(cfg["label_offset_hours"] * 60), "needs": cfg["day_needs"],
                               "pm10_limit": cfg["limits"]["pm10"], "pm25_limit": cfg["limits"]["pm25"]}).df()


def verdicts(t: pd.DataFrame) -> dict:
    out = {}
    for k in ("pm10", "pm25"):
        both = t[t[f"{k}_over"].notna() & t[f"{k}_over_wrong_clock"].notna()]
        a, b = both[f"{k}_over"].astype(bool), both[f"{k}_over_wrong_clock"].astype(bool)
        out[k] = {"station_days": len(both), "over": int(a.sum()), "changed": int((a != b).sum()),
                  "missed": int((a & ~b).sum()), "false": int((~a & b).sum())}
    return out
