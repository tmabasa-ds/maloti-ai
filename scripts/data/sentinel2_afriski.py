"""Sentinel-2 over the Afriski resort itself and over the study site nearest it (M01), as a sighting check on the site ranking.

The resort (28.82278 S, 28.72806 E) is 3.7 km from the centre of M01, just outside its 3 km circle. Both are read the same way
as in sentinel2_check.py, for every May to September pass of 2018 to 2026 (without 2020). These winters have all been scored;
this is a description of where snow lies and no model reads it.

    python scripts/data/sentinel2_afriski.py
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
import sentinel2_check as s2  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "data" / "practice" / "sentinel2_afriski.csv"
POINTS = {"AFRISKI": (28.72806, -28.82278), "M01": (28.7, -28.8)}
WINTERS = (2018, 2019, 2021, 2022, 2023, 2024, 2025, 2026)


def main() -> int:
    to = Transformer.from_crs(4326, 32735, always_xy=True)
    pts = [(k, *to.transform(*v)) for k, v in POINTS.items()]
    tiles = sorted({s2.tile_of(x - s2.HALF_M, y + s2.HALF_M) for _, x, y in pts})
    folders = [f"sentinel-s2-l2a-cogs/35/J/{t}/{y}/{m}/" for t in tiles for y in WINTERS for m in (5, 6, 7, 8, 9)]
    with ThreadPoolExecutor(16) as ex:
        scenes = [p for found in ex.map(s2.listing, folders) for p in found]
    with ProcessPoolExecutor(24) as ex:
        rows = [r for got in ex.map(s2.scene, [(p, pts) for p in scenes]) for r in got]
    d = pd.DataFrame(rows).sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last")
    d.sort_values(["date", "site_id"]).round(4).to_csv(OUT, index=False)
    print(len(scenes), "scenes,", len(d), "site-days ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
