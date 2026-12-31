"""Snow over the whole range from Sentinel-2, in 500 m cells, by the rule of scripts/data/sentinel2_check.py.

    python scripts/map/sentinel2_box.py --years 2025 2026 --out W/s2_box.npz

Writes `dates` and `cells` [date, north to south, west to east]: 0 not seen, 1 clear without snow, 2 clear with snow. The cells are those of
maloti.everywhere (UTM zone 35 south). The winters 2025 and 2026 were opened by the blind test on 29 December 2026.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from sentinel2_check import BUCKET, CLOUDY, SNOW_GREEN, SNOW_NDSI, get, listing, offset  # noqa: E402

from maloti.everywhere import CELL_M, EAST0, NORTH0, NX, NY  # noqa: E402


def tiles() -> list[str]:
    """Grid squares of zone 35 that hold any of the cells."""
    col = lambda e: "JKLMNPQR"[int(e // 1e5) - 1]  # noqa: E731
    row = lambda n: "ABCDEFGHJKLMNPQRSTUV"[int(n // 1e5) % 20]  # noqa: E731
    es, ns = np.arange(EAST0, EAST0 + NX * CELL_M, 5e4).tolist() + [EAST0 + NX * CELL_M - 1], np.arange(NORTH0 - NY * CELL_M, NORTH0, 5e4).tolist() + [NORTH0 - 1]
    return sorted({col(e) + row(n) for e in es for n in ns})


def scene(prefix: str):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds

    name = prefix.rstrip("/").split("/")[-1]
    day = name.split("_")[2]
    try:
        less = offset(json.loads(get(f"{BUCKET}/{prefix}{name}.json"))["properties"])
        got = {}
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="5", GDAL_HTTP_RETRY_DELAY="2"):
            for band in ("SCL", "B03", "B11"):
                with rasterio.open(f"{BUCKET}/{prefix}{band}.tif") as src:
                    b = src.bounds
                    c0, c1 = max(0, int(np.ceil((b.left - EAST0) / CELL_M))), min(NX, int((b.right - EAST0) // CELL_M))
                    r0, r1 = max(0, int(np.ceil((NORTH0 - b.top) / CELL_M))), min(NY, int((NORTH0 - b.bottom) // CELL_M))
                    if c1 <= c0 or r1 <= r0:
                        return None
                    win = from_bounds(EAST0 + c0 * CELL_M, NORTH0 - r1 * CELL_M, EAST0 + c1 * CELL_M, NORTH0 - r0 * CELL_M, src.transform)
                    h, w = r1 - r0, c1 - c0
                    if band == "SCL":
                        c = src.read(1, window=win, out_shape=(h * 5, w * 5), resampling=Resampling.nearest)
                        seen = np.isin(c, CLOUDY).reshape(h, 5, w, 5).mean((1, 3)) < 0.2
                        if not seen.any():
                            return None
                    else:
                        got[band] = src.read(1, window=win, out_shape=(h, w), resampling=Resampling.average).astype(float)
        green, swir = (np.clip(got[k] - less, 1, None) / 1e4 for k in ("B03", "B11"))
        snow = ((green - swir) / (green + swir) >= SNOW_NDSI) & (green >= SNOW_GREEN)
        return f"{day[:4]}-{day[4:6]}-{day[6:]}", r0, c0, np.where(seen, 1 + snow, 0).astype("uint8")
    except Exception as e:  # one unreadable scene is reported and left out, never filled in
        print("left out", name, type(e).__name__, str(e)[:100], flush=True)
        return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--years", type=int, nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    jobs = [p for t in tiles() for y in a.years for m in range(5, 10) for p in listing(f"sentinel-s2-l2a-cogs/35/J/{t}/{y}/{m}/")]
    print(tiles(), len(jobs), "scenes", flush=True)
    by: dict[str, np.ndarray] = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for i, got in enumerate(ex.map(scene, jobs)):
            if got:
                day, r0, c0, v = got
                box = by.setdefault(day, np.zeros((NY, NX), "uint8"))[r0:r0 + v.shape[0], c0:c0 + v.shape[1]]
                box[:] = np.where(box == 0, v, box)
            if i % 200 == 0:
                print(i, len(by), flush=True)
    dates = sorted(by)
    np.savez_compressed(a.out, dates=np.array(dates), cells=np.stack([by[d] for d in dates]))
    print(len(dates), "days ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
