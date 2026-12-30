"""The storm the Live page replays: each site's chance the afternoon before, and what the satellites saw that morning.

    python scripts/site/storm_replay.py --replay W/replay.pkl

replay.pkl is written by scripts/live/replay.py (the live program over 2023 and 2024, models taught up to 2022).
What was seen is Sentinel-2 where it saw enough ground, otherwise our snow reader on MODIS, otherwise cloud.
Writes web/data/storm.json.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FIRST, LAST = "2024-09-19", "2024-09-27"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replay", type=Path, required=True)
    a = ap.parse_args(argv)
    data = ROOT / "data" / "practice"
    d = pd.read_pickle(a.replay)
    d = d.assign(date=d.date.dt.strftime("%Y-%m-%d"))
    d = d[d.date.between(FIRST, LAST)]
    s2 = pd.read_csv(data / "sentinel2.csv.gz")
    s2 = s2[s2.valid_fraction >= 0.7].set_index(["site_id", "date"]).snow_share
    own = pd.read_csv(data / "snow_reading.csv.gz").dropna(subset=["snow"]).set_index(["site_id", "date"]).snow
    sites = sorted(d.site_id.unique())

    def seen(k):
        if k in s2.index:
            return int(s2[k] >= 0.05)
        return int(own[k]) if k in own.index else None

    days = []
    for date, g in d.groupby("date"):
        g = g.set_index("site_id")
        days.append({"date": date, "chance": [round(float(g.cover_maloti[s]) * 100) for s in sites], "seen": [seen((s, date)) for s in sites]})
    out = {"schema": "maloti.storm-replay/1", "sites": sites, "days": days}
    (ROOT / "web" / "data" / "storm.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    for x in days:
        yes = [s for s in x["seen"] if s is not None]
        print(x["date"], "likely", sum(c >= 50 for c in x["chance"]), "seen", len(yes), "snowy", sum(yes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
