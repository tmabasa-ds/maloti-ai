"""What MODIS measured under its own cloud mask, at the development sites. Development winters only.

MOD10A1 and MYD10A1 carry two layers: the snow map, where pixels called cloudy are blanked, and the raw NDSI, which keeps the
measured value. Sentinel-2 shows that mornings with a lot of snow are nearly always blanked as cloud, so this script keeps
summaries of the raw NDSI over every pixel of a site, blanked or not. It makes no snow call itself.

    python scripts/data/modis_raw_ndsi.py --year 2022 --platform terra --out out/raw_terra_2022.csv
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from modis_labels_pc import COLLECTION, PROTOCOL, ROOT, STAC, one_per_tile, read_day, retry, sealed_years  # noqa: E402

BANDS = ("NDSI", "NDSI_Snow_Cover", "NDSI_Snow_Cover_Algorithm_Flags_QA")
CLOUD = 250
QUANTILES = (5, 25, 50, 75, 95)
SHARES = (0.1, 0.2, 0.4, 0.6, 0.75)


def describe(v: dict) -> dict:
    raw, cover, flags = (np.asarray(v[b], dtype=float) for b in BANDS)
    ok = (raw >= -10000) & (raw <= 10000)
    x, cloud = raw[ok] / 1e4, cover == CLOUD
    hidden = raw[ok & cloud] / 1e4
    bits = flags[flags < 255].astype(int)
    out = {"n": len(raw), "has_raw": ok.mean(), "cloud": cloud.mean(), "mean": x.mean() if len(x) else np.nan, "std": x.std() if len(x) else np.nan}
    out |= {f"p{q}": np.percentile(x, q) if len(x) else np.nan for q in QUANTILES}
    out |= {f"ge{int(s * 100)}": (x >= s).sum() / len(raw) for s in SHARES}
    out |= {"hidden_mean": hidden.mean() if len(hidden) else np.nan, "hidden_ge40": (hidden >= 0.4).sum() / len(raw), "hidden_ge60": (hidden >= 0.6).sum() / len(raw)}
    return out | {f"bit{b}": ((bits >> b) & 1).sum() / len(raw) for b in (1, 2, 3, 4, 5, 6)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--platform", choices=["terra", "aqua"], required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    if a.year in sealed_years(protocol) or a.year >= 2025:
        raise SystemExit(f"{a.year} is a test winter or later. This script never reads it.")
    import pystac_client

    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    bbox = [sites.longitude.min() - 0.1, sites.latitude.min() - 0.1, sites.longitude.max() + 0.1, sites.latitude.max() + 0.1]
    lo, hi = protocol["endpoint"]["season_months"]
    catalog = pystac_client.Client.open(STAC)
    by_day = defaultdict(list)
    for m in pd.date_range(f"{a.year}-{lo:02d}-01", f"{a.year}-{hi:02d}-01", freq="MS"):
        search = catalog.search(collections=[COLLECTION], bbox=bbox, datetime=f"{m:%Y-%m-%d}/{m + pd.offsets.MonthEnd(0):%Y-%m-%d}")
        for item in retry(lambda s=search: list(s.items())):
            day = pd.Timestamp(item.properties.get("start_datetime") or item.datetime).tz_localize(None).normalize()
            if item.properties.get("platform", "").lower() == a.platform and day.year == a.year:
                by_day[day].append(item)
    geometry: dict = {}

    def one(d):
        vals = read_day(one_per_tile(by_day[d]), sites, geometry, BANDS)
        return [{"site_id": s, "date": str(d.date()), **describe(v)} for s, v in vals.items()]

    days = sorted(by_day)
    rows = one(days[0])
    with ThreadPoolExecutor(a.workers) as ex:
        for i, got in enumerate(ex.map(one, days[1:])):
            rows += got
            if i % 20 == 0:
                print(days[i + 1].date(), len(rows), flush=True)
    t = pd.DataFrame(rows)
    t = t[t.n == t.groupby("site_id").n.transform("max")]  # a site needs its whole circle, not one tile's half of it
    if set(sites.site_id) - set(t.site_id):
        raise SystemExit("A site has no pixels all winter")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    t.sort_values(["date", "site_id"]).round(3).to_csv(a.out, index=False)
    print(len(t), "rows,", len(days), "days ->", a.out)
    print(t[["has_raw", "cloud", "ge40", "hidden_ge40"]].mean().round(3).to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
