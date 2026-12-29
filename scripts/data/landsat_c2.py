"""Snow at the development sites from Landsat 7, 8 and 9, Collection 2 surface reflectance, from Microsoft Planetary Computer.

The same cells and the same snow rule as landsat_check.py, whose Collection 1 archive ends in 2021. Used for the round 7 exam
(2021 to 2024) and for 2018 and 2019, where both archives exist and can be compared. For exam winters it prints how much of the
ground was seen, never how much snow there was.

    python scripts/data/landsat_c2.py --year 2022 --out out/landsat_2022.csv
"""
from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from landsat_check import ROOT, read_sites  # noqa: E402
from modis_labels_pc import STAC, retry  # noqa: E402

from maloti import blind  # noqa: E402

COLLECTION, SCALE = "landsat-c2-l2", (0.0000275, -0.2)
PLATFORMS = ("landsat-5", "landsat-7", "landsat-8", "landsat-9")

TIFF = (b"II*\0", b"II+\0", b"MM\0*", b"MM\0+")  # how an image file starts; a few files in the archive hold something else
MOST_UNREADABLE = 0.01  # a sound file that still cannot be read is left out by name; more than this share stops the download
# The archive sometimes refuses a request (403). GDAL remembers the refusal for the whole run, so every later try fails too unless told not to.
GDAL = {"CPL_VSIL_CURL_NON_CACHED": "/vsicurl/https://landsateuwest.blob.core.windows.net",
        "GDAL_HTTP_MAX_RETRY": "3", "GDAL_HTTP_RETRY_DELAY": "2", "GDAL_HTTP_RETRY_CODES": "403,429,500,502,503,504"}


def usable(qa: np.ndarray, cirrus: bool) -> np.ndarray:
    """The Collection 1 choice in Collection 2 bits: drop cloud, its edge and its shadow, unless the pixel is snow with high confidence."""
    snow = (qa >> 12) & 3 == 3
    cloud = ((qa >> 3) & 1 == 1) | ((qa >> 1) & 1 == 1) | ((qa >> 10) & 3 == 3)
    if cirrus:
        cloud |= (qa >> 14) & 3 == 3
    return (qa & 1 == 0) & (qa > 0) & ~(cloud & ~snow)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    if not blind.may_read(a.year):
        raise SystemExit("2025 and later are test winters. Only the one planned run may read them (docs/BLIND_TEST.md).")
    os.environ.update(GDAL)
    import planetary_computer
    import pystac_client
    import rasterio
    import requests
    from pyproj import Transformer

    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")[["site_id", "longitude", "latitude"]]
    bbox = [sites.longitude.min() - 0.05, sites.latitude.min() - 0.05, sites.longitude.max() + 0.05, sites.latitude.max() + 0.05]
    catalog, items = pystac_client.Client.open(STAC), {}
    for m in pd.date_range(f"{a.year}-05-01", f"{a.year}-09-01", freq="MS"):
        search = catalog.search(collections=[COLLECTION], bbox=bbox, datetime=f"{m:%Y-%m-%d}/{m + pd.offsets.MonthEnd(0):%Y-%m-%d}")
        items |= {i.id: i for i in retry(lambda s=search: list(s.items())) if i.properties.get("platform") in PLATFORMS and {"green", "swir16", "qa_pixel"} <= set(i.assets)}

    def signed(item) -> dict:
        return {k: planetary_computer.sign(item.assets[k].href) for k in ("qa_pixel", "green", "swir16")}

    def first_bytes(url: str) -> bytes:
        r = requests.get(url, headers={"Range": "bytes=0-3"}, timeout=60)
        r.raise_for_status()
        return r.content[:4]

    def one(item) -> list[dict]:
        bad = [k for k, u in signed(item).items() if retry(lambda u=u: first_bytes(u)) not in TIFF]
        if bad:
            damaged.append(item.id)
            print("damaged in the archive (not an image file), left out:", item.id, bad, flush=True)
            return []

        def read():
            url = signed(item)
            with rasterio.open(url["qa_pixel"]) as q, rasterio.open(url["green"]) as g, rasterio.open(url["swir16"]) as s:
                e, n = Transformer.from_crs(4326, q.crs, always_xy=True).transform(sites.longitude.to_numpy(), sites.latitude.to_numpy())
                platform = item.properties["platform"]
                return read_sites(sites, e, n, q, ((g, SCALE), (s, SCALE)), lambda x: usable(x, platform in PLATFORMS[2:]), 1.0, {"date": f"{item.datetime:%Y-%m-%d}", "sensor": platform})
        try:
            return retry(read)
        except rasterio.errors.RasterioIOError as e:
            unreadable.append(item.id)
            print("unreadable after five tries, left out:", item.id, str(e)[-60:], flush=True)
            return []

    rows, unreadable, damaged = [], [], []
    with ThreadPoolExecutor(a.workers) as ex:
        for i, got in enumerate(ex.map(one, [items[k] for k in sorted(items)])):
            rows += got
            if i % 50 == 0:
                print(i, "of", len(items), len(rows), flush=True)
    if len(unreadable) > MOST_UNREADABLE * len(items):
        raise SystemExit(f"{len(unreadable)} of {len(items)} scenes could not be read; that is a fault, not a damaged file")
    d = pd.DataFrame(rows).sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last").sort_values(["date", "site_id"])
    a.out.parent.mkdir(parents=True, exist_ok=True)
    d.round(4).to_csv(a.out, index=False)
    print(len(items), "scenes,", len(damaged), "damaged,", len(unreadable), "unreadable,",
          len(d), "site-mornings,", int((d.valid_fraction >= 0.7).sum()), "clear, by satellite", d.sensor.value_counts().to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
