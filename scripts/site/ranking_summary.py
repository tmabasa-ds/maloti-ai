"""Write web/data/ranking.json: the sites where snow lies most often, as groups that hold across ten satellite records.

No single record gives a firm order, so a site is placed by how many of the ten put it in the top 20 of the 97 sites.

    python scripts/site/ranking_summary.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA, HELD = ROOT / "data" / "practice", ROOT / "data" / "blind"
NEAR_AFRISKI = "M01"
CLEAR, SNOW, TOP = 0.7, 0.05, 20
GROUPS = ((10, 10), (8, 9), (6, 7))  # in the top 20 on this many records


def records() -> dict[str, pd.DataFrame]:
    """Each record as one row per clear site-morning, with y: was snow on the ground."""
    reader = pd.read_csv(DATA / "snow_reading.csv.gz")
    out = {"own": reader[reader.snow.notna()].assign(y=lambda x: x.snow)}
    for name, files in (("terra", (DATA / "labels.csv.gz", DATA / "labels_terra_2020.csv.gz", HELD / "labels_terra.csv.gz")),
                        ("aqua", (DATA / "labels_aqua.csv.gz", DATA / "labels_aqua_2020.csv.gz", HELD / "labels_aqua.csv.gz"))):
        d = pd.concat([pd.read_csv(f) for f in files])
        d = d[d.valid_fraction >= CLEAR]
        for rule, col in (("strict", "snow_pixel_share"), ("wide", "snow_pixel_share_ndsi10")):
            for least in (0.05, 0.1):
                out[f"{name}_{rule}_{int(least * 100)}"] = d.assign(y=(d[col] >= least).astype(int))
    s = pd.concat([pd.read_csv(DATA / "sentinel2.csv.gz"), pd.read_csv(HELD / "sentinel2.csv.gz")]).drop_duplicates(["site_id", "date"])
    out["sentinel2"] = s[s.valid_fraction >= CLEAR].assign(y=lambda x: (x.snow_share >= SNOW).astype(int))
    return out


def build() -> dict:
    ranks = pd.DataFrame({n: d.groupby("site_id").y.mean().rank(ascending=False, method="min") for n, d in records().items()}).astype(int)
    held = (ranks <= TOP).sum(axis=1)
    sites = pd.read_csv(DATA / "sites.csv").set_index("site_id")
    groups = []
    for least, most in GROUPS:
        ids = sorted(held[held.between(least, most)].index, key=lambda i: -sites.latitude[i])  # north to south
        groups.append({"least": least, "most": most, "sites": ids})
    a = pd.read_csv(DATA / "sentinel2_afriski.csv")
    both = a[a.valid_fraction >= CLEAR].pivot(index="date", columns="site_id", values="snow_share").dropna() >= SNOW
    mine = ranks.loc[NEAR_AFRISKI]
    return {"schema": "maloti.ranking-site/2", "sites": len(ranks), "records": ranks.shape[1], "top": TOP, "groups": groups,
            "afriski": {"site_id": NEAR_AFRISKI, "held": int(held[NEAR_AFRISKI]), "best": int(mine.min()), "worst": int(mine.max()),
                        "mornings": len(both), "agree": round(float((both.AFRISKI == both.M01).mean()), 4)}}


if __name__ == "__main__":
    path = ROOT / "web" / "data" / "ranking.json"
    path.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
