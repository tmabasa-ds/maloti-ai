"""Write web/data/ranking.json: the 20 sites with snow on the ground most often, from the snow record the Sites page counts.

    python scripts/site/ranking_summary.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NEAR_AFRISKI = "M01"  # the site closest to the Afriski resort, about 3.7 km away


def build() -> dict:
    obs = pd.read_csv(ROOT / "data" / "practice" / "snow_reading.csv.gz")
    g = obs[obs.snow.notna()].groupby("site_id").snow.agg(["sum", "size"])
    g = g.assign(share=g["sum"] / g["size"]).sort_values("share", ascending=False)
    ids = list(g.index)
    return {"schema": "maloti.ranking-site/1", "sites": len(ids), "afriski": {"site_id": NEAR_AFRISKI, "rank": ids.index(NEAR_AFRISKI) + 1},
            "top": [{"rank": i + 1, "site_id": s, "share": round(float(g.share[s]), 4), "snowy": int(g["sum"][s]), "clear": int(g["size"][s])} for i, s in enumerate(ids[:20])]}


if __name__ == "__main__":
    path = ROOT / "web" / "data" / "ranking.json"
    path.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(build()["afriski"])
