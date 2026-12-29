"""Terra or Aqua snow maps of one winter from NASA's own archive (NSIDC, version 6.1), with a NASA Earthdata token in EARTHDATA_TOKEN.

Microsoft's copy, used for every development winter, has no maps from 26 June to 31 August 2025. NASA's files hold the same arrays. This
script picks the same pixels and works out the same numbers as modis_labels_pc.py and modis_raw_ndsi.py, by calling them.

    python scripts/blind/modis_nasa.py --year 2024 --month 7 --platform terra --check                  (must equal the record we already hold)
    python scripts/blind/modis_nasa.py --year 2025 --month 7 --platform terra --out-dir out            (the planned run only)

Prints which files were read, never how much snow there was.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from modis_labels_pc import BANDS as LABEL_BANDS  # noqa: E402
from modis_labels_pc import NDSI_SNOW_MIN, ROOT, site_pixels, summarise  # noqa: E402
from modis_raw_ndsi import BANDS as RAW_BANDS  # noqa: E402
from modis_raw_ndsi import describe  # noqa: E402

from maloti import blind  # noqa: E402

PRODUCT = {"terra": "MOD10A1", "aqua": "MYD10A1"}
SPHERE, TILE_M, CELLS = 6371007.181, 1111950.5196666666, 2400
SINUSOIDAL = f"+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R={SPHERE} +units=m +no_defs"
LABELS = ["site_id", "date", "valid_fraction", "snow_pixel_share", "snow_pixel_share_ndsi10", "n_pixels", "ndsi_threshold"]
MOST_UNREADABLE = 2  # files a month; more than this is a fault, and the run stops before anything is scored


def tile(h: int, v: int):
    """What site_pixels needs to know about a tile: size, map projection, position."""
    from rasterio.transform import from_origin

    return SimpleNamespace(width=CELLS, height=CELLS, crs=SINUSOIDAL, transform=from_origin((h - 18) * TILE_M, (9 - v) * TILE_M, TILE_M / CELLS, TILE_M / CELLS))


def listing(product: str, days: pd.DatetimeIndex, sites: pd.DataFrame) -> dict[str, dict]:
    """{day: {(h, v): address}}. Of two versions of one file, the one processed last."""
    import requests

    box = f"{sites.longitude.min() - 0.1},{sites.latitude.min() - 0.1},{sites.longitude.max() + 0.1},{sites.latitude.max() + 0.1}"
    q = {"short_name": product, "version": "61", "bounding_box": box, "temporal": f"{days[0]:%Y-%m-%d}T00:00:00Z,{days[-1]:%Y-%m-%d}T23:59:59Z", "page_size": 2000}
    r = requests.get("https://cmr.earthdata.nasa.gov/search/granules.umm_json", params=q, timeout=120)
    r.raise_for_status()
    found = defaultdict(dict)
    for i in r.json()["items"]:
        for u in i["umm"]["RelatedUrls"]:
            m = re.search(rf"/{product}\.A(\d{{7}})\.h(\d\d)v(\d\d)\.061\.(\d+)\.hdf$", u["URL"])
            if m and u["URL"].startswith("https"):
                day, key = pd.to_datetime(m[1], format="%Y%j"), (int(m[2]), int(m[3]))
                if days[0] <= day <= days[-1] and m[4] > found[f"{day:%Y-%m-%d}"].get(key, ("", ""))[0]:
                    found[f"{day:%Y-%m-%d}"][key] = (m[4], u["URL"])
    return {d: {k: v[1] for k, v in t.items()} for d, t in found.items()}


def listing_copies(product: str, days: pd.DatetimeIndex, sites: pd.DataFrame) -> dict[str, dict]:
    """The same from Microsoft's store, which keeps NASA's original files beside its copies. Only for checking this script without a login."""
    import pystac_client
    from modis_labels_pc import COLLECTION, STAC

    box = [sites.longitude.min() - 0.1, sites.latitude.min() - 0.1, sites.longitude.max() + 0.1, sites.latitude.max() + 0.1]
    items = pystac_client.Client.open(STAC).search(collections=[COLLECTION], bbox=box, datetime=f"{days[0]:%Y-%m-%d}/{days[-1]:%Y-%m-%d}").items()
    found = defaultdict(dict)
    for i in sorted(items, key=lambda i: i.id.rsplit(".", 1)[-1]):
        m = re.match(rf"{product}\.A(\d{{7}})\.h(\d\d)v(\d\d)\.", i.id)
        if m and days[0] <= pd.to_datetime(m[1], format="%Y%j") <= days[-1]:
            found[f"{pd.to_datetime(m[1], format='%Y%j'):%Y-%m-%d}"][int(m[2]), int(m[3])] = i.assets["hdf"].href
    return dict(found)


def arrays(url: str) -> dict[str, np.ndarray]:
    """The four arrays of one file."""
    import requests
    from pyhdf.SD import SD, SDC

    for i in range(6):
        try:
            if "blob.core.windows.net" in url:
                import planetary_computer
                r = requests.get(planetary_computer.sign(url), timeout=180)
            else:
                r = requests.get(url, headers={"Authorization": f"Bearer {os.environ['EARTHDATA_TOKEN']}"}, timeout=180)
            r.raise_for_status()
            if not r.content.startswith(b"\x0e\x03\x13\x01"):
                raise OSError("not an HDF file (is the token still valid?)")
            break
        except OSError:
            if i == 5:
                raise
            time.sleep(5 * 2**i)
    with tempfile.NamedTemporaryFile(suffix=".hdf") as f:
        f.write(r.content)
        f.flush()
        h = SD(f.name, SDC.READ)
        out = {b: h.select(b).get() for b in {*LABEL_BANDS, *RAW_BANDS}}
        h.end()
    if any(a.shape != (CELLS, CELLS) for a in out.values()):
        raise ValueError(f"Unexpected size in {url}")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--month", type=int, required=True, choices=range(5, 10))
    ap.add_argument("--platform", choices=list(PRODUCT), required=True)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--copies", action="store_true", help="with --check: read NASA's files from Microsoft's store, no login")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)
    if a.copies and not a.check:
        raise SystemExit("--copies is for checking only")
    if not blind.may_read(a.year):
        raise SystemExit(f"{a.year} is a test winter. Only the one planned run may read it (docs/BLIND_TEST.md).")
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    first = pd.Timestamp(a.year, a.month, 1)
    files = (listing_copies if a.copies else listing)(PRODUCT[a.platform], pd.date_range(first, first + pd.offsets.MonthEnd(0)), sites)
    pixels, bad = {k: site_pixels(tile(*k), sites) for k in {k for t in files.values() for k in t}}, []

    def one(day: str) -> dict:
        vals = defaultdict(lambda: defaultdict(list))
        for k, url in sorted(files[day].items()):
            window, picks = pixels[k]
            if window is None:
                continue
            try:
                got = arrays(url)
            except Exception as e:  # reported and counted; the site-day then lacks pixels and is dropped, never filled in
                bad.append(url.rsplit("/", 1)[-1])
                print("could not read", bad[-1], type(e).__name__, str(e)[:80], flush=True)
                continue
            for s, (r, c) in picks.items():
                for b in got:
                    vals[s][b].extend(got[b][r + window.row_off, c + window.col_off].tolist())
        return vals
    with ThreadPoolExecutor(a.workers) as ex:
        days = dict(zip(sorted(files), ex.map(one, sorted(files)), strict=True))
    if len(bad) > MOST_UNREADABLE:
        raise SystemExit(f"{len(bad)} files could not be read; that is a fault, not a damaged file")
    labels = pd.DataFrame([{"site_id": s, "date": d, **summarise(v), "ndsi_threshold": NDSI_SNOW_MIN / 100} for d, got in days.items() for s, v in got.items()])[LABELS]
    raw = pd.DataFrame([{"site_id": s, "date": d, **describe(v)} for d, got in days.items() for s, v in got.items()])
    labels, raw = (t[t[n] == t.groupby("site_id")[n].transform("max")] for t, n in ((labels, "n_pixels"), (raw, "n")))
    labels, raw = (t.sort_values(["date", "site_id"], ignore_index=True) for t in (labels.round(5), raw.drop(columns="n").round(3)))
    print(a.platform, first.strftime("%Y-%m"), len(files), "days,", sum(map(len, files.values())), "files,", len(bad), "unreadable,", len(labels), "site-days", flush=True)
    if a.check:
        for name, t in ((("labels", "labels_aqua")[a.platform == "aqua"], labels), (f"raw_{a.platform}", raw)):
            held = pd.read_csv(ROOT / "data" / "practice" / f"{name}.csv.gz")
            held = held[held.date.str[:7] == f"{first:%Y-%m}"]
            both = t.merge(held, on=["site_id", "date"], suffixes=("", "_held"))
            worst = {c: float((both[c] - both[f"{c}_held"]).abs().max()) for c in t if c not in ("site_id", "date")}
            blank = any((both[c].isna() != both[f"{c}_held"].isna()).any() for c in worst)
            off = {c: v for c, v in worst.items() if v > 0.0011}
            print(name, "NASA", len(t), "held", len(held), "both", len(both), "largest difference", max(worst.values()), "SAME" if not off and not blank else f"DIFFERENT {off}")
            for c in off:
                g = both[(both[c] - both[f"{c}_held"]).abs() > 0.0011]
                print(" ", c, len(g), "site-days on", {d: (n, [u.rsplit("/", 1)[-1] for u in files[d].values()]) for d, n in g.date.value_counts().items()})
                print(g[["site_id", "date", c, f"{c}_held"]].head(5).to_string())
            if off or blank or len(both) < 0.99 * len(held):
                raise SystemExit("NASA's files and the record we hold do not agree")
        return 0
    a.out_dir.mkdir(parents=True, exist_ok=True)
    for name, t in ((f"labels_{a.platform}", labels), (f"raw_{a.platform}", raw)):
        t.to_csv(a.out_dir / f"{name}_{first:%Y-%m}.csv", index=False)
    (a.out_dir / f"files_{a.platform}_{first:%Y-%m}.json").write_text(json.dumps({"files": sorted(u.rsplit("/", 1)[-1] for t in files.values() for u in t.values()), "unreadable": bad}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
