"""Snow at the study sites from Sentinel-2, as an independent check on MODIS Terra. Development winters only.

Sentinel-2 passes at about 10:00 local time, close to Terra, every five days or less, with 10 to 20 m pixels. Reflectance is
averaged to 500 m cells inside each 6 km box and the MODIS rule is applied to those cells (NDSI at least 0.4), so the two shares
are comparable. Files are read from the open sentinel-cogs bucket on AWS, no login.

    python scripts/data/sentinel2_check.py --years 2018 2019 2021 2022 2023 2024 --out sentinel2.csv
"""
from __future__ import annotations

import argparse
import json
import os
import re
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import blind

ROOT = Path(__file__).resolve().parents[2]
BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
HALF_M, CELLS = 3000, 12
CLOUDY = (0, 1, 3, 8, 9, 10)  # scene classes: no data, saturated, cloud shadow, cloud, cirrus
SNOW_NDSI, SNOW_GREEN = 0.4, 0.1


def get(url: str, tries: int = 5) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
    raise AssertionError("unreachable")


def listing(prefix: str) -> list[str]:
    return re.findall(r"<Prefix>([^<]+_L2A/)</Prefix>", get(f"{BUCKET}/?list-type=2&delimiter=/&prefix={prefix}").decode())


def tile_of(east: float, north: float) -> str:
    """Grid square in zone 35 that holds this point. Tiles run about 10 km past their square to the east and south."""
    return "JKLMNPQR"[int(east // 1e5) - 1] + "ABCDEFGHJKLMNPQRSTUV"[int(north // 1e5) % 20]


def offset(props: dict) -> int:
    """From processing baseline 04.00, files carry 1000 extra counts unless the archive already removed them."""
    version = props.get("s2:processing_baseline") or re.search(r"_N(\d{2})(\d{2})_", props["s2:product_uri"]).expand(r"\1.\2")
    return 0 if props.get("earthsearch:boa_offset_applied") or float(version) < 4 else 1000


def scene(args) -> list[dict]:
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds

    prefix, sites = args
    name = prefix.rstrip("/").split("/")[-1]
    try:
        less = offset(json.loads(get(f"{BUCKET}/{prefix}{name}.json"))["properties"])
        rows, got = [], {}
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2"):
            for band in ("SCL", "B03", "B11"):
                with rasterio.open(f"{BUCKET}/{prefix}{band}.tif") as src:
                    for sid, e, n in sites:
                        if band != "SCL" and not got[sid]["seen"].any():
                            continue
                        win = from_bounds(e - HALF_M, n - HALF_M, e + HALF_M, n + HALF_M, src.transform)
                        if band == "SCL":
                            k = 5  # five class samples across each 500 m cell
                            c = src.read(1, window=win, out_shape=(CELLS * k, CELLS * k), resampling=Resampling.nearest, boundless=True, fill_value=0)
                            bad = np.isin(c, CLOUDY).reshape(CELLS, k, CELLS, k).mean((1, 3))
                            got[sid] = {"seen": bad < 0.2}
                        else:
                            got[sid][band] = src.read(1, window=win, out_shape=(CELLS, CELLS), resampling=Resampling.average).astype(float)
        c = (np.arange(CELLS) + 0.5) * 2 * HALF_M / CELLS - HALF_M
        circle = np.hypot(*np.meshgrid(c, c)) <= HALF_M
        for sid, g in got.items():
            see = g["seen"] & circle
            share = np.nan
            if see.any():
                green, swir = np.clip(g["B03"] - less, 1, None) / 1e4, np.clip(g["B11"] - less, 1, None) / 1e4
                snow = ((green - swir) / (green + swir) >= SNOW_NDSI) & (green >= SNOW_GREEN)
                share = (snow & see).sum() / circle.sum()
            rows.append({"site_id": sid, "date": f"{name.split('_')[2][:4]}-{name.split('_')[2][4:6]}-{name.split('_')[2][6:]}", "scene": name,
                         "valid_fraction": see.sum() / circle.sum(), "snow_share": share})
        return rows
    except Exception as e:  # one unreadable scene is reported and left out, never filled in
        print("left out", name, type(e).__name__, str(e)[:100], flush=True)
        return []


def main(argv=None) -> int:
    from pyproj import Transformer

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--years", type=int, nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--months", type=int, nargs="+", default=[5, 6, 7, 8, 9])
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args(argv)
    if not all(blind.may_read(y) for y in a.years):
        raise SystemExit("2025 and later are test winters. Only the one planned run may read them (docs/BLIND_TEST.md).")
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    e, n = Transformer.from_crs(4326, 32735, always_xy=True).transform(sites.longitude, sites.latitude)
    by_tile: dict[str, list] = {}
    for sid, x, y in zip(sites.site_id, e, n, strict=True):
        by_tile.setdefault(tile_of(x - HALF_M, y + HALF_M), []).append((sid, x, y))
    jobs = [(p, s) for t, s in by_tile.items() for y in a.years for m in a.months for p in listing(f"sentinel-s2-l2a-cogs/35/J/{t}/{y}/{m}/")]
    print({t: len(s) for t, s in by_tile.items()}, len(jobs), "scenes", flush=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, got in enumerate(ex.map(scene, jobs)):
            rows += got
            if i % 200 == 0:
                print(i, len(rows), flush=True)
    d = pd.DataFrame(rows).sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last")  # a scene split in two: keep the fuller part
    d.sort_values(["date", "site_id"]).round(4).to_csv(a.out, index=False)
    print(len(d), "site-days ->", a.out, "pid", os.getpid())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
