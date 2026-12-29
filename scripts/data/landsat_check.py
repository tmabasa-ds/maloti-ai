"""Snow at the development sites from Landsat 5, 7 and 8, as a second independent check that reaches back to 2000.

Landsat passes at about 09:45 local time, close to Terra, every 8 to 16 days, with 30 m pixels. Reflectance is averaged to the
same 500 m cells as sentinel2_check.py and the same rule is applied (NDSI at least 0.4, green at least 0.1). No model is trained
on it. Files are read from Google's open copy of Landsat Collection 1, no login. Winters 2000 to 2019 only.

    python scripts/data/landsat_check.py --out data/practice/landsat.csv.gz
"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
import pandas as pd
from sentinel2_check import CELLS, HALF_M, ROOT, SNOW_GREEN, SNOW_NDSI, get

BUCKET = "gcp-public-data-landsat"
API = f"https://storage.googleapis.com/storage/v1/b/{BUCKET}/o"
SENSORS = {"LT05": (2, 5), "LE07": (2, 5), "LC08": (3, 6)}  # green and shortwave infrared bands
PATHS, ROWS = ("168", "169", "170", "171"), ("079", "080", "081", "082")
SEEN_MIN = 0.6  # share of a cell's pixels that must be usable. Landsat 7 lost about 22% of each scene to stripes after May 2003


def scenes(first: int = 2000, last: int = 2019) -> list[str]:
    def one(a):
        out, token = [], ""
        while True:
            d = json.loads(get(f"{API}?prefix={a[0]}/01/{a[1]}/{a[2]}/&delimiter=/&maxResults=1000&pageToken={token}"))
            out += d.get("prefixes", [])
            token = d.get("nextPageToken", "")
            if not token:
                return out
    with ThreadPoolExecutor(16) as ex:
        found = [p for got in ex.map(one, [(s, p, r) for s in SENSORS for p in PATHS for r in ROWS]) for p in got]
    best: dict = {}
    for p in sorted(found, key=lambda p: p.split("_")[-3]):  # by processing date, so the newest copy of a scene wins
        name = p.split("/")[-2]
        if "_RT" not in name and first <= int(name[17:21]) <= last and name[17:21] != "2020" and 5 <= int(name[21:23]) <= 9:
            best[name[:25].replace(name[5:9], "")] = p
    return sorted(best.values())


def usable(qa: np.ndarray, landsat8: bool) -> np.ndarray:
    """Pixels to use. The quality band's cloud call is ignored where it also calls snow with high confidence, so that snow is not thrown away."""
    snow = (qa >> 9) & 3 == 3
    cloud = ((qa >> 4) & 1 == 1) | ((qa >> 7) & 3 == 3)
    if landsat8:
        cloud |= (qa >> 11) & 3 == 3
    return (qa & 1 == 0) & (qa > 0) & ~(cloud & ~snow)


def meta_scale(meta: dict, band: int) -> tuple[float, float]:
    return float(meta[f"REFLECTANCE_MULT_BAND_{band}"]), float(meta[f"REFLECTANCE_ADD_BAND_{band}"])


def read_sites(sites: pd.DataFrame, east, north, qa_src, bands, keep, sun: float, extra: dict) -> list[dict]:
    """Snow share of every site that lies wholly inside one scene. `keep` turns the quality band into usable pixels."""
    from rasterio.windows import from_bounds

    b, px = qa_src.bounds, int(2 * HALF_M / 30)
    cell = (np.arange(px) * CELLS // px)
    idx = (cell[:, None] * CELLS + cell[None, :]).ravel()
    mid = (np.arange(CELLS) + 0.5) * 2 * HALF_M / CELLS - HALF_M
    circle = (np.hypot(*np.meshgrid(mid, mid)) <= HALF_M).ravel()
    size = np.bincount(idx, minlength=CELLS**2)
    rows = []
    for sid, x, y in zip(sites.site_id, east, north, strict=True):
        if not (b.left < x - HALF_M and x + HALF_M < b.right and b.bottom < y - HALF_M and y + HALF_M < b.top):
            continue
        win = from_bounds(x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M, qa_src.transform).round_offsets().round_lengths()
        qa = qa_src.read(1, window=win, out_shape=(px, px))
        ok = keep(qa)
        row = {"site_id": sid, **extra, "valid_fraction": 0.0, "snow_share": np.nan}
        if ok.mean() > 0.2:
            refl = []
            for src, (mult, add) in bands:
                dn = src.read(1, window=win, out_shape=(px, px)).astype(float)
                ok &= dn > 0
                refl.append((dn * mult + add) / sun)
            many = np.bincount(idx, ok.ravel(), CELLS**2)
            g, s = (np.bincount(idx, np.where(ok, r, 0).ravel(), CELLS**2) / np.maximum(many, 1) for r in refl)
            see = (many / size >= SEEN_MIN) & circle
            row["valid_fraction"] = see.sum() / circle.sum()
            if see.any():
                snow = ((g - s) / np.maximum(g + s, 1e-6) >= SNOW_NDSI) & (g >= SNOW_GREEN)
                row["snow_share"] = (snow & see).sum() / circle.sum()
        if ok.any() or row["valid_fraction"] > 0 or (qa != 1).mean() > 0.9:
            rows.append(row)
    return rows


def scene(args) -> list[dict]:
    import rasterio
    from pyproj import Transformer

    prefix, sites = args
    name = prefix.rstrip("/").split("/")[-1]
    sensor, date = name[:4], f"{name[17:21]}-{name[21:23]}-{name[23:25]}"
    green_band, swir_band = SENSORS[sensor]
    try:
        meta = dict(re.findall(r"^\s*(\w+) = (\S+)\s*$", get(f"https://storage.googleapis.com/{BUCKET}/{prefix}{name}_MTL.txt").decode(), re.M))
        sun = np.sin(np.radians(float(meta["SUN_ELEVATION"])))
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2"):
            url = f"/vsicurl/https://storage.googleapis.com/{BUCKET}/{prefix}{name}"
            with rasterio.open(f"{url}_BQA.TIF") as qa_src, rasterio.open(f"{url}_B{green_band}.TIF") as g_src, rasterio.open(f"{url}_B{swir_band}.TIF") as s_src:
                e, n = Transformer.from_crs(4326, qa_src.crs, always_xy=True).transform(sites.longitude.to_numpy(), sites.latitude.to_numpy())
                bands = (g_src, meta_scale(meta, green_band)), (s_src, meta_scale(meta, swir_band))
                rows = read_sites(sites, e, n, qa_src, bands, lambda qa: usable(qa, sensor == "LC08"), sun, {"date": date, "sensor": sensor})
        return rows
    except Exception as e:  # one unreadable scene is reported and left out, never filled in
        print("left out", name, type(e).__name__, str(e)[:120], flush=True)
        return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args(argv)
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")[["site_id", "longitude", "latitude"]]
    todo = scenes()
    if a.limit:
        todo = todo[:: max(1, len(todo) // a.limit)]
    print(len(todo), "scenes", flush=True)
    rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for i, got in enumerate(ex.map(scene, [(p, sites) for p in todo])):
            rows += got
            if i % 200 == 0:
                print(i, len(rows), flush=True)
    d = pd.DataFrame(rows).sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last")
    d.sort_values(["date", "site_id"]).round(4).to_csv(a.out, index=False)
    print(len(d), "site-mornings ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
