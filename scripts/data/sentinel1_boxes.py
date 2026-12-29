"""Sentinel-1 radar brightness at the study sites, from Digital Earth Africa's open terrain-corrected archive on AWS, no login.

Radar sees through cloud, day and night. Files are read at their built-in quarter size (cells of about 80 m, plain averages of the full
pixels), and a box 6 km wide around each site is kept. Winters 2018 to 2024, May to September. Never touches a test winter.

    python scripts/data/sentinel1_boxes.py --year 2021 --out boxes_2021.npz
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BUCKET = "https://deafrica-sentinel-1.s3.af-south-1.amazonaws.com"
STEP = 0.0008  # degrees, four full pixels
ROWS, COLS = 34, 38  # about 6 km each way at 30 S


NOTES = ("datetime", "sat:relative_orbit", "sat:orbit_state", "platform")
NO_NOTES: set[str] = set()  # files whose notes are missing from the archive


def has_notes(key: str) -> bool:
    return bool(re.search("<KeyCount>1<", get(f"{BUCKET}/?list-type=2&prefix={key}_metadata.json").decode()))


def get(url: str, tries: int = 5) -> bytes:
    for i in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(2**i)
    raise AssertionError("unreachable")


def corners(sites: pd.DataFrame) -> dict[str, list]:
    """For each one-degree tile (named by its south-west corner), the part of each site's box that lies in it."""
    out: dict[str, list] = {}
    for i, (lat, lon) in enumerate(zip(sites.latitude, sites.longitude, strict=True)):
        top, left = round(-lat / STEP) - ROWS // 2, round(lon / STEP) - COLS // 2  # cells south of the equator, cells east of Greenwich
        for r in {top // 1250, (top + ROWS - 1) // 1250}:
            for c in {left // 1250, (left + COLS - 1) // 1250}:
                out.setdefault(f"S{r + 1:02d}E{c:03d}", []).append((i, top - r * 1250, left - c * 1250))
    return out


def keys(tile: str, year: int, month: int) -> list[str]:
    out, token = [], ""
    while True:
        x = get(f"{BUCKET}/?list-type=2&prefix=s1_rtc/{tile}/{year}/{month:02d}/" + (f"&continuation-token={urllib.parse.quote(token)}" if token else "")).decode()
        out += [k[: -len("_VV.tif")] for k in re.findall("<Key>([^<]*)", x) if k.endswith("_VV.tif")]
        more = re.search("<NextContinuationToken>([^<]*)", x)
        if not more:
            return out
        token = more[1]


def small(url: str) -> np.ndarray:
    import rasterio

    for i in range(5):
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_CHUNK_SIZE="1048576"), rasterio.open(url, overview_level=1) as s:
                return s.read(1)
        except rasterio.errors.RasterioError:
            if i == 4:
                raise
            time.sleep(2**i)
    raise AssertionError("unreachable")


def scene(job) -> tuple[list, list]:
    key, parts = job
    meta = json.loads(get(f"{BUCKET}/{key}_metadata.json"))["properties"] if key not in NO_NOTES else dict.fromkeys(NOTES)
    vv, vh, mask = (small(f"{BUCKET}/{key}_{b}.tif") for b in ("VV", "VH", "MASK"))
    good = (mask == 1) & (vv > 0) & (vh > 0)
    rows, boxes = [], []
    for i, top, left in parts:
        r, c = np.arange(max(top, 0), min(top + ROWS, 1250)), np.arange(max(left, 0), min(left + COLS, 1250))
        at = np.ix_(r, c)
        if not good[at].any():
            continue
        box = np.full((2, ROWS, COLS), np.nan, "float32")
        for b, a in enumerate((vv, vh)):
            box[b][np.ix_(r - top, c - left)] = np.where(good[at], a[at], np.nan)
        boxes.append(box)
        rows.append((i, *(meta[n] for n in NOTES), key))
    return rows, boxes


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args(argv)
    if a.year >= 2025:
        raise SystemExit("2025 and later are test winters. This script never reads them.")
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    tiles = corners(sites)
    with ThreadPoolExecutor(a.workers) as ex:
        found = list(ex.map(lambda j: [(k, tiles[j[0]]) for k in keys(*j)], [(t, a.year, m) for t in tiles for m in range(5, 10)]))
        jobs = [j for f in found for j in f]
        print(a.year, len(jobs), "files", flush=True)
        every = sorted({j[0] for j in jobs})
        NO_NOTES.update(k for k, ok in zip(every, ex.map(has_notes, every), strict=True) if not ok)
        done = list(ex.map(scene, jobs))
    rows = [r for d in done for r in d[0]]
    d = pd.DataFrame(rows, columns=["site", "time", "orbit", "direction", "platform", "key"])
    take = d.key.str.split("/").str[2:6].str.join("/")  # date and pass number: the same pass over a neighbouring tile has the same notes
    for c in ("time", "orbit", "direction", "platform"):
        d[c] = d[c].fillna(d.groupby(take)[c].transform("first"))
    lost = d.time.isna()
    print("no notes anywhere, left out:", sorted(d.key[lost].unique()), flush=True)
    boxes = np.stack([b for x in done for b in x[1]])[~lost.to_numpy()]
    d = d[~lost]
    np.savez_compressed(a.out, box=np.log10(boxes).astype("float16") * 10, **{c: d[c].to_numpy(dtype=str if c != "site" and c != "orbit" else int) for c in d})
    print(a.year, len(d), "site-passes at", d.site.nunique(), "sites ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
