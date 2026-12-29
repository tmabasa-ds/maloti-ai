"""Do the files for the test winters exist? Lists names and counts them. Opens no image and prints no snow value.

    python scripts/blind/available.py open     (NOAA, ECMWF, Sentinel-2 and VIIRS, on open buckets)
    python scripts/blind/available.py modis    (Terra, Aqua and Landsat, on Microsoft Planetary Computer)

2024 is counted beside 2025 and 2026 as a yardstick.
"""
from __future__ import annotations

import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "data"))
YEARS, MONTHS = (2024, 2025, 2026), (5, 6, 7, 8, 9)


def get(url: str) -> str:
    for i in range(6):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read().decode()
        except OSError:
            if i == 5:
                raise
    raise AssertionError("unreachable")


def s3(bucket: str, prefix: str, delimiter: str = "") -> list[str]:
    out, token = [], ""
    while True:
        t = get(f"https://{bucket}/?list-type=2&prefix={prefix}{'&delimiter=/' if delimiter else ''}{'&continuation-token=' + urllib.parse.quote(token, safe='') if token else ''}")
        out += re.findall(r"<CommonPrefixes><Prefix>([^<]+)<", t) if delimiter else re.findall(r"<Key>([^<]+)</Key>", t)
        more = re.search(r"<NextContinuationToken>([^<]+)", t)
        if not more:
            return out
        token = more[1]


def days(y: int, before: int = 0) -> list[pd.Timestamp]:
    return list(pd.date_range(f"{y}-05-01", f"{y}-09-30") - pd.Timedelta(days=before))


def noaa(day: pd.Timestamp) -> list[str]:
    have = {k.rsplit("/", 1)[-1] for k in s3("noaa-gefs-pds.s3.amazonaws.com", f"gefs.{day:%Y%m%d}/00/atmos/pgrb2sp25/ge")}
    want = [f"{m}.t00z.pgrb2s.0p25.f{h:03d}{e}" for m in ("gec00", "gep01", "gep02", "gep03", "gep04") for h in (3, 6, 12, 18, 24, 30) for e in ("", ".idx")]
    return [w for w in want if w not in have]


def ecmwf(day: pd.Timestamp) -> list[str]:
    gone = []
    for kind, tail in (("oper", "oper-fc"), ("enfo", "enfo-ef")):
        have = set()
        page = ""
        while True:
            t = json.loads(get(f"https://storage.googleapis.com/storage/v1/b/ecmwf-open-data/o?fields=items/name,nextPageToken&prefix={day:%Y%m%d}/00z/ifs/0p25/{kind}/{day:%Y%m%d}000000-{page}"))
            have |= {i["name"].rsplit("/", 1)[-1] for i in t.get("items", [])}
            if "nextPageToken" not in t:
                break
            page = "&pageToken=" + t["nextPageToken"]
        gone += [f"{kind}{h}{e}" for h in (6, 12, 18, 24, 30) for e in (".grib2", ".index") if f"{day:%Y%m%d}000000-{h}h-{tail}{e}" not in have]
    return gone


def viirs(job) -> int:
    sat, day = job
    products = ("VIIRS-IMG-GEO-TC", "VIIRS-I1-SDR", "VIIRS-I3-SDR", "VIIRS-I5-SDR")
    names = [set(re.findall(r"_d(\d{8}_t\d{7})", " ".join(s3(f"noaa-nesdis-{sat}-pds.s3.amazonaws.com", f"{p}/{day:%Y/%m/%d}/")))) for p in products]
    return len({n for n in set.intersection(*names) if "0900" <= n[10:14] <= "1400"})


def open_buckets() -> None:
    from pyproj import Transformer
    from sentinel2_check import HALF_M, tile_of

    with ThreadPoolExecutor(24) as ex:
        for name, f in (("NOAA ensemble", noaa), ("ECMWF", ecmwf)):
            for y in YEARS:
                runs = days(y, 1)
                bad = {f"{d:%Y-%m-%d}": g for d, g in zip(runs, ex.map(f, runs), strict=True) if g}
                print(name, y, len(runs), "runs, with files missing:", {k: v if len(v) < 6 else f"{len(v)} files" for k, v in bad.items()} or "none", flush=True)
        for sat in ("snpp", "n20", "n21"):
            for y in YEARS:
                n = list(ex.map(viirs, [(sat, d) for d in days(y)]))
                empty = [f"{d:%m-%d}" for d, v in zip(days(y), n, strict=True) if not v]
                print("VIIRS", sat, y, "days with files 09:00 to 14:00 UTC:", sum(v > 0 for v in n), "of", len(n), "| files a day, middle:", sorted(n)[len(n) // 2], "| empty:", empty, flush=True)
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    e, n = Transformer.from_crs(4326, 32735, always_xy=True).transform(sites.longitude, sites.latitude)
    tiles = sorted({tile_of(x - HALF_M, y + HALF_M) for x, y in zip(e, n, strict=True)})
    for y in YEARS:
        c = {m: sum(len(s3("sentinel-cogs.s3.us-west-2.amazonaws.com", f"sentinel-s2-l2a-cogs/35/J/{t}/{y}/{m}/", "/")) for t in tiles) for m in MONTHS}
        print("Sentinel-2", y, "scenes over", len(tiles), "tiles by month:", c, flush=True)


def planetary() -> None:
    import pystac_client
    from modis_labels_pc import STAC, retry

    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    box = [sites.longitude.min() - 0.05, sites.latitude.min() - 0.05, sites.longitude.max() + 0.05, sites.latitude.max() + 0.05]
    catalog = pystac_client.Client.open(STAC)
    for collection in ("modis-10A1-061", "landsat-c2-l2"):
        for y in YEARS:
            seen, by = defaultdict(set), Counter()
            for m in MONTHS:
                last = pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)
                search = catalog.search(collections=[collection], bbox=box, datetime=f"{y}-{m:02d}-01/{last:%Y-%m-%d}")
                for i in retry(lambda s=search: list(s.items())):
                    who, p = i.properties.get("platform"), i.properties
                    day = pd.Timestamp(p.get("start_datetime") or i.datetime).strftime("%Y-%m-%d")
                    if day[:4] == str(y) and 5 <= int(day[5:7]) <= 9:
                        seen[who].add((day, p.get("modis:horizontal-tile"), p.get("modis:vertical-tile")))
                        by[who, m] += 1
            for who in sorted(seen):
                have = Counter(d for d, *_ in seen[who])
                gone = [f"{d:%m-%d}" for d in days(y) if f"{d:%Y-%m-%d}" not in have]
                print(collection, who, y, "days", len(have), "| tiles a day", dict(Counter(have.values())), "| by month", {m: by[who, m] for m in MONTHS},
                      "| days without:", gone if collection.startswith("modis") else len(gone), flush=True)


if __name__ == "__main__":
    {"open": open_buckets, "modis": planetary}[sys.argv[1]]()
