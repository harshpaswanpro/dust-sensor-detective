"""dustcheck run: load the readings, test the checks, log every issue, write the results and the page."""

import argparse
import csv
import json
import logging
import sys
import warnings
from pathlib import Path

import yaml

from . import charts, daily, festival, issues, readings, site, study, sun
from .checks import Settings

log = logging.getLogger("dustcheck")


def run(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    path = root / cfg["data"]
    r = readings.load(path)
    peers = [r.peers(i) for i in range(len(r.stations))]
    count = int(sum((~(v != v)).sum() for v in (r.values["pm10"], r.values["pm25"])))
    log.info("%d stations, %s to %s", len(r.stations), r.times[0], r.times[-1])
    clock = sun.test_label(r)
    log.info("sunlight puts the file's clock %.2f hours ahead of UTC, though it is labelled UTC", clock["median_hours"])
    tested = study.run(r, peers, cfg)
    s = Settings(**tested["settings"])
    log.info("settings from the early months: %s", tested["settings"])
    logged = issues.find(r, peers, s)
    table = daily.table(path, cfg)
    found = {"data": {"stations": len(r.stations), "readings": count, "first": str(r.times[0]), "last": str(r.times[-1])}, "clock": clock,
             "days": daily.verdicts(table), "festival": festival.silence(r), "totals": issues.totals(logged), "study": tested}
    out = root / "results"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(json.dumps(found, indent=1, default=str) + "\n", encoding="utf-8", newline="\n")
    with (out / "issues.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["station", "problem", "started", "hours", "what_was_seen", "verdict"])
        w.writerows([e.station, e.kind, e.start, e.hours, e.detail, e.verdict] for e in logged)
    table.to_csv(out / "daily.csv", index=False, lineterminator="\n")
    data = site.page_data(r, peers, cfg, found, logged)
    charts.draw(r, found, data["sunlight"], root / "assets")
    site.write_page(root / "docs" / "index.html", data)
    late = [tested["late"][k] for k in study.FAULTS]
    caught, planted = sum(x["caught"] for x in late), sum(x["planted"] for x in late)
    log.info("%d issues logged; %d of %d planted faults caught in the later months", len(logged), caught, planted)
    return found


def main() -> None:
    p = argparse.ArgumentParser(prog="dustcheck", description=__doc__)
    p.add_argument("command", choices=["run"])
    p.add_argument("--root", type=Path, default=Path.cwd(), help="folder with config.yml and data/")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)
    warnings.filterwarnings("ignore", message=".*All-NaN.*", category=RuntimeWarning)
    try:
        run(a.root)
    except (OSError, ValueError) as e:
        log.error("%s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
