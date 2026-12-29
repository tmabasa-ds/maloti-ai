"""Daily MOD10A1.061 site labels for earlier development seasons, read from Microsoft Planetary Computer (no login).

Reproduces earth_engine/export_snow.js without Earth Engine: same product (Terra MOD10A1 collection 6.1), same validity rule
(NDSI 0-100, Basic QA best or good, algorithm flag bit 0 clear), same thresholds (NDSI 40 and 10), same 3 km site buffers.
Earth Engine weights each 500 m pixel by its overlap with the buffer; here a pixel counts when its centre is inside the buffer.
Run it on 2024 too and compare with data/dev2024/maloti_snow_2024.csv before trusting earlier years.

It refuses every season the protocol uses as a test season, so it can never read a sealed label.

    python scripts/data/modis_labels_pc.py --year 2019 --out data/dev_earlier/maloti_snow_2019.csv
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = ROOT / "protocol" / "protocol.json"
SITES = ROOT / "data" / "dev2024" / "maloti_sites.csv"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "modis-10A1-061"
BANDS = ("NDSI_Snow_Cover", "NDSI_Snow_Cover_Basic_QA", "NDSI_Snow_Cover_Algorithm_Flags_QA")
BUFFER_M = 3000.0
NDSI_SNOW_MIN = 40
NDSI_SENSITIVITY = 10
EARTH_R = 6371008.8


def sealed_years(protocol: dict) -> set[int]:
    return {int(s["test_year"]) for s in protocol["splits"]["stages"]}


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * EARTH_R * np.arcsin(np.sqrt(a))


def retry(fn, attempts: int = 5, wait: float = 10.0):
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # network, token expiry, throttling: retry then fail loudly
            if i == attempts - 1:
                raise
            print(f"retry {i + 1}: {e}", file=sys.stderr, flush=True)
            time.sleep(wait * 2**i)


def site_pixels(src, sites: pd.DataFrame):
    """For one tile: the window that holds every buffer, and per site the (row, col) of pixels whose centre lies in its buffer."""
    from pyproj import Transformer
    from rasterio.windows import Window

    to_tile = Transformer.from_crs("EPSG:4326", src.crs, always_xy=True)
    to_geo = Transformer.from_crs(src.crs, "EPSG:4326", always_xy=True)
    xs, ys = to_tile.transform(sites.longitude.to_numpy(), sites.latitude.to_numpy())
    pad = BUFFER_M * 1.6  # sinusoidal x is stretched away from the central meridian
    inv = ~src.transform
    cols, rows = [], []
    for x, y in zip(xs, ys, strict=True):
        for dx in (-pad, pad):
            for dy in (-pad, pad):
                c, r = inv * (x + dx, y + dy)
                cols.append(c); rows.append(r)
    c0, c1 = max(0, math.floor(min(cols))), min(src.width, math.ceil(max(cols)) + 1)
    r0, r1 = max(0, math.floor(min(rows))), min(src.height, math.ceil(max(rows)) + 1)
    if c0 >= c1 or r0 >= r1:
        return None, {}
    rr, cc = np.mgrid[r0:r1, c0:c1]
    px, py = src.transform * (cc + 0.5, rr + 0.5)
    lon, lat = to_geo.transform(px, py)
    picks = {}
    for s in sites.itertuples():
        inside = haversine_m(s.latitude, s.longitude, lat, lon) <= BUFFER_M
        if inside.any():
            picks[s.site_id] = (rr[inside] - r0, cc[inside] - c0)
    return Window(c0, r0, c1 - c0, r1 - r0), picks


def one_per_tile(items):
    """The archive lists some days twice (a reprocessed granule beside the old one). Keep the newest of each tile, so no pixel counts twice."""
    best = {}
    for item in sorted(items, key=lambda i: i.id.rsplit(".", 1)[-1]):  # ids end in the processing time
        best[item.properties.get("modis:horizontal-tile"), item.properties.get("modis:vertical-tile")] = item
    return list(best.values())


def read_day(items, sites, geometry_cache, bands=BANDS):
    """Pixel values per site for one acquisition day, merged across tiles. Each pixel belongs to exactly one tile."""
    import planetary_computer
    import rasterio

    vals = defaultdict(lambda: {b: [] for b in bands})
    for item in items:
        tile = (item.properties.get("modis:horizontal-tile"), item.properties.get("modis:vertical-tile"))
        arrays = {}
        for band in bands:
            href = planetary_computer.sign(item.assets[band].href)

            def load(href=href, tile=tile):
                with rasterio.open(href) as src:
                    if tile not in geometry_cache:
                        geometry_cache[tile] = site_pixels(src, sites)
                    window, _ = geometry_cache[tile]
                    return None if window is None else src.read(1, window=window)
            arrays[band] = retry(load)
        window, picks = geometry_cache[tile]
        if window is None:
            continue
        for sid, (r, c) in picks.items():
            for band in bands:
                vals[sid][band].extend(arrays[band][r, c].tolist())
    return vals


def summarise(site_vals: dict) -> dict:
    ndsi = np.asarray(site_vals["NDSI_Snow_Cover"], dtype=float)
    qa = np.asarray(site_vals["NDSI_Snow_Cover_Basic_QA"], dtype=float)
    flags = np.asarray(site_vals["NDSI_Snow_Cover_Algorithm_Flags_QA"], dtype=np.int64)
    valid = (ndsi >= 0) & (ndsi <= 100) & (qa <= 1) & ((flags & 1) == 0)
    return dict(valid_fraction=float(valid.mean()), snow_pixel_share=float(((ndsi >= NDSI_SNOW_MIN) & valid).mean()),
                snow_pixel_share_ndsi10=float(((ndsi >= NDSI_SENSITIVITY) & valid).mean()), n_pixels=int(ndsi.size))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sites", default=str(SITES))
    ap.add_argument("--platform", choices=["terra", "aqua"], default="terra", help="aqua (MYD10A1) is only for checking Terra and for extra looks, never the study label")
    ap.add_argument("--limit-days", type=int, default=None, help="smoke test: first N days only")
    a = ap.parse_args(argv)
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    if a.year in sealed_years(protocol) or a.year >= 2025:
        raise SystemExit(f"{a.year} is a sealed test season or later. This script never reads it.")
    lo, hi = protocol["endpoint"]["season_months"]
    sites = pd.read_csv(a.sites)

    import planetary_computer  # noqa: F401  (fail early if the extra packages are missing)
    import pystac_client

    catalog = pystac_client.Client.open(STAC)
    bbox = [sites.longitude.min() - 0.1, sites.latitude.min() - 0.1, sites.longitude.max() + 0.1, sites.latitude.max() + 0.1]
    days = pd.date_range(f"{a.year}-{lo:02d}-01", pd.Timestamp(f"{a.year}-{hi:02d}-01") + pd.offsets.MonthEnd(0))
    if a.limit_days:
        days = days[: a.limit_days]
    by_day = defaultdict(list)
    for month_start in pd.date_range(days[0], days[-1], freq="MS"):
        month_end = min(month_start + pd.offsets.MonthEnd(0), days[-1])
        search = catalog.search(collections=[COLLECTION], bbox=bbox, datetime=f"{month_start:%Y-%m-%d}/{month_end:%Y-%m-%d}")
        for item in retry(lambda s=search: list(s.items())):
            if item.properties.get("platform", "").lower() != a.platform:
                continue  # Terra (MOD10A1) and Aqua (MYD10A1) share a collection; the study label is Terra
            day = pd.Timestamp(item.properties.get("start_datetime") or item.datetime).tz_localize(None).normalize()
            by_day[day].append(item)
    rows, missing, geometry_cache = [], [], {}
    for d in days:
        items = one_per_tile(by_day.get(d, []))
        if not items:
            missing.append(str(d.date()))
            continue
        vals = read_day(items, sites, geometry_cache)
        for s in sites.itertuples():
            if s.site_id not in vals:
                continue  # that day has only the other of the two tiles; counted below, never filled in
            rows.append(dict(site_id=s.site_id, date=str(d.date()), **summarise(vals[s.site_id]), ndsi_threshold=NDSI_SNOW_MIN / 100,
                             source=f"planetary-computer:{COLLECTION}", granules=";".join(sorted(i.id for i in items))))
        print(d.date(), len(items), "granules", flush=True)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame(rows)
    # A site needs its whole buffer. On days when one of the two tiles is missing, a buffer on the tile edge is only half seen.
    never = set(sites.site_id) - set(table.site_id)
    if never:
        raise SystemExit(f"No pixels all season for {sorted(never)}")
    whole = table.n_pixels == table.groupby("site_id").n_pixels.transform("max")
    dropped = (len(days) - len(missing)) * len(sites) - int(whole.sum())
    table = table[whole]
    table.to_csv(out, index=False)
    out.with_suffix(".missing.json").write_text(json.dumps(missing, indent=2), encoding="utf-8")
    print(f"{len(table)} rows, {len(missing)} days without a {a.platform} granule, {dropped} site-days left out because a tile was missing -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
