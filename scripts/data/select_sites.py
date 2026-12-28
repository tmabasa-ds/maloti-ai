"""Choose the development sites by a fixed rule that uses elevation only, never snow.

Rule: every point of a regular 0.1 degree lattice over the Maloti-Drakensberg whose 3 km surroundings average at least
MIN_ELEVATION_M. Neighbouring points are about 10 km apart, so no two 3 km circles overlap. The original 20 protocol sites are
appended unchanged (marked core=1) so results can be compared with earlier work; lattice points within 6 km of one are dropped.

Elevation comes from the AWS Terrain Tiles (SRTM here), the same source as the website map. Terrain columns are buffer means,
like earth_engine/export_snow.js, and are checked against that export at the 20 core sites when this script runs.

    python scripts/data/select_sites.py --out data/practice/sites.csv
"""
from __future__ import annotations

import argparse
import io
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "data" / "dev2024" / "maloti_sites.csv"
TILES = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium"
ZOOM = 11  # about 67 m per pixel at 29 S
NORTH, SOUTH, WEST, EAST = -28.5, -31.0, 27.7, 29.6
STEP_DEG = 0.1
MIN_ELEVATION_M = 2500.0
BUFFER_M = 3000.0
CORE_GAP_M = 6000.0
EARTH_R = 6371008.8


def tile_xy(lat, lon):
    n = 2**ZOOM
    return (lon + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n


def fetch_tile(xy):
    with urllib.request.urlopen(f"{TILES}/{ZOOM}/{xy[0]}/{xy[1]}.png", timeout=60) as r:
        rgb = np.asarray(Image.open(io.BytesIO(r.read())).convert("RGB"), dtype=np.float64)
    return xy, rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768


def mosaic():
    x0, y0 = (int(v) for v in tile_xy(NORTH + 0.1, WEST - 0.1))
    x1, y1 = (int(v) for v in tile_xy(SOUTH - 0.1, EAST + 0.1))
    with ThreadPoolExecutor(8) as ex:
        tiles = dict(ex.map(fetch_tile, [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]))
    dem = np.vstack([np.hstack([tiles[x, y] for x in range(x0, x1 + 1)]) for y in range(y0, y1 + 1)])
    return dem, x0, y0


def terrain(dem, x0, y0, lat, lon) -> dict:
    """Means over the pixels within BUFFER_M: elevation, slope, sine and cosine of the downslope direction (0 = north, 90 = east)."""
    fx, fy = tile_xy(lat, lon)
    c, r = (fx - x0) * 256, (fy - y0) * 256
    res = 2 * np.pi * EARTH_R * np.cos(np.radians(lat)) / (256 * 2**ZOOM)
    n = int(BUFFER_M / res) + 2
    r0, c0 = int(r), int(c)
    z = dem[r0 - n:r0 + n + 1, c0 - n:c0 + n + 1]
    yy, xx = np.mgrid[r0 - n:r0 + n + 1, c0 - n:c0 + n + 1] + 0.5
    inside = np.hypot(xx - c, yy - r) * res <= BUFFER_M
    dy, dx = np.gradient(z, res)  # dy grows southward
    aspect = np.arctan2(-dx, dy)  # downslope direction, clockwise from north
    return dict(elevation_m=z[inside].mean(), slope_deg=np.degrees(np.arctan(np.hypot(dx, dy)))[inside].mean(),
                aspect_sin=np.sin(aspect)[inside].mean(), aspect_cos=np.cos(aspect)[inside].mean(), relief_m=np.ptp(z[inside]))


def distance_m(lat1, lon1, lat2, lon2):
    return EARTH_R * np.hypot(np.radians(lat2 - lat1), np.radians(lon2 - lon1) * np.cos(np.radians(lat1)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    dem, x0, y0 = mosaic()
    core = pd.read_csv(CORE)
    check = pd.DataFrame([terrain(dem, x0, y0, s.latitude, s.longitude) for s in core.itertuples()])
    for col, limit in (("elevation_m", 25.0), ("slope_deg", 4.0), ("aspect_sin", 0.1), ("aspect_cos", 0.1)):
        gap = (check[col] - core[col]).abs().max()
        print(f"largest gap to the Earth Engine export at the core sites, {col}: {gap:.3f}")
        if gap > limit:
            raise SystemExit(f"{col} differs from the Earth Engine export by more than {limit}")
    core = core.assign(core=1, relief_m=check.relief_m)
    rows = []
    for lat in np.round(np.arange(NORTH, SOUTH - 1e-9, -STEP_DEG), 2):
        for lon in np.round(np.arange(WEST, EAST + 1e-9, STEP_DEG), 2):
            if distance_m(lat, lon, core.latitude, core.longitude).min() < CORE_GAP_M:
                continue
            t = terrain(dem, x0, y0, lat, lon)
            if t["elevation_m"] >= MIN_ELEVATION_M:
                rows.append(dict(site_id=f"H{round(-lat * 10):03d}{round(lon * 10):03d}", latitude=lat, longitude=lon, **t, core=0))
    out = pd.concat([core, pd.DataFrame(rows)], ignore_index=True)[["site_id", "latitude", "longitude", "elevation_m", "slope_deg", "aspect_sin",
                                                                      "aspect_cos", "relief_m", "core"]]
    out.round(4).to_csv(a.out, index=False)
    print(f"{len(rows)} high sites and {len(core)} core sites written to {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
