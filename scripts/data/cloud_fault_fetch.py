"""Fetch the data for the cloud-fault test (docs/CLOUD_FAULT_DESIGN.md). It prints how much was read, never how much snow there was.

    python scripts/data/cloud_fault_fetch.py sites
    python scripts/data/cloud_fault_fetch.py stations --out data/cloudfault   (after sites)
    python scripts/data/cloud_fault_fetch.py modis    --range atlas --winter 2010 --out out
    python scripts/data/cloud_fault_fetch.py landsat  --range atlas --winter 2010 --out out
    python scripts/data/cloud_fault_fetch.py sentinel --range atlas --winter 2020 --out out
    python scripts/data/cloud_fault_fetch.py gefs     --winter 2010 --out out   (all ranges at once)

MODIS, Landsat and Sentinel-2 come from Microsoft Planetary Computer, forecasts from NOAA on AWS, heights from the AWS Terrain
Tiles. None needs a login.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import cloud_fault_ranges as cfr  # noqa: E402

GZ = {"index": False, "compression": {"method": "gzip", "mtime": 0}}


def sites_of(name: str) -> pd.DataFrame:
    return pd.read_csv(cfr.DATA / f"{name}_sites.csv.gz")


def pick_sites() -> None:
    """The SITES highest points of a 0.1 degree lattice in each box, by the mean height of the 3 km around them. Snow is never looked at."""
    import select_sites as s

    from maloti.providers import gefs
    cfr.DATA.mkdir(parents=True, exist_ok=True)
    url = f"{gefs.REFORECAST}/2016/2016081000/c00/Days%3A1-10/hgt_sfc_2016081000_c00.grib2"
    first, last = gefs.parse_index(gefs._get(url + ".idx").decode())[0][:2]
    ground = whole(gefs._get(url, first, last))
    for name, r in cfr.RANGES.items():
        s.NORTH, s.SOUTH, s.WEST, s.EAST = r["box"]
        dem, x0, y0 = s.mosaic()
        rows = [{"latitude": round(float(lat), 2), "longitude": round(float(lon), 2), **s.terrain(dem, x0, y0, lat, lon)}
                for lat in np.arange(s.NORTH, s.SOUTH - 1e-9, -s.STEP_DEG) for lon in np.arange(s.WEST, s.EAST + 1e-9, s.STEP_DEG)]
        d = pd.DataFrame(rows).nlargest(cfr.SITES, "elevation_m").sort_values(["latitude", "longitude"], ignore_index=True)
        d.insert(0, "site_id", [f"{name}{i:03d}" for i in range(len(d))])
        d.round(4).to_csv(cfr.DATA / f"{name}_sites.csv.gz", **GZ)
        lats, lons = grid(name)
        pd.DataFrame(ground[index(lats, lons)].round(1), index=pd.Index(lats, name="latitude"), columns=lons).to_csv(cfr.DATA / f"{name}_orography.csv")
        print(name, len(d), "sites,", d.elevation_m.min().round(), "to", d.elevation_m.max().round(), "m")


def add_stations(out: Path) -> None:
    """The snow stations (SNOTEL, US Department of Agriculture) in the Great Basin box and above the lattice's lowest site: added as sites,
    and their daily snow water kept as a judge no cloud can blind. Prints counts, never amounts."""
    import urllib.parse
    import urllib.request

    import select_sites as s
    api = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/"

    def get(path, **q):
        with urllib.request.urlopen(f"{api}{path}?{urllib.parse.urlencode(q)}", timeout=300) as r:
            return json.loads(r.read())
    n, so, w, e = cfr.RANGES["basin"]["box"]
    d = sites_of("basin")
    d = d[d.site_id.str.startswith("basin")]
    found = [x for x in get("stations", stationTriplets="*:NV:SNTL,*:UT:SNTL", activeOnly="false") if so <= x["latitude"] <= n and w <= x["longitude"] <= e]
    s.NORTH, s.SOUTH, s.WEST, s.EAST = n, so, w, e
    dem, x0, y0 = s.mosaic()
    rows, snow = [], []
    for x in found:
        t = s.terrain(dem, x0, y0, x["latitude"], x["longitude"])
        if t["elevation_m"] < d.elevation_m.min():
            continue
        sid = "snotel" + x["stationTriplet"].split(":")[0]
        got = get("data", stationTriplets=x["stationTriplet"], elements="WTEQ", duration="DAILY", beginDate="2002-11-01", endDate="2024-03-31")
        v = [(q["date"], q["value"]) for y in got for z in y["data"] for q in z["values"] if q.get("value") is not None]
        if v:
            rows.append({"site_id": sid, "latitude": x["latitude"], "longitude": x["longitude"], **t})
            snow.append(pd.DataFrame(v, columns=["date", "swe_in"]).assign(site_id=sid))
    pd.concat([d, pd.DataFrame(rows).sort_values("site_id")], ignore_index=True).round(4).to_csv(out / "basin_sites.csv.gz", **GZ)
    k = pd.concat(snow)[["site_id", "date", "swe_in"]]
    k = k[pd.to_datetime(k.date).dt.month.isin([11, 12, 1, 2, 3])]
    k.to_csv(out / "basin_stations.csv.gz", **GZ)
    print(len(found), "stations in the box,", len(rows), "high enough,", len(k), "station-mornings")


def grid(name: str) -> tuple[np.ndarray, np.ndarray]:
    n, s, w, e = cfr.RANGES[name]["box"]
    return np.arange(np.ceil(n * 4) / 4, np.floor(s * 4) / 4 - 0.01, -0.25), np.arange(np.floor(w * 4) / 4, np.ceil(e * 4) / 4 + 0.01, 0.25)


def index(lats, lons):
    return np.ix_(np.round((90 - lats) * 4).astype(int), np.round((lons % 360) * 4).astype(int))


def whole(message: bytes) -> np.ndarray:
    import eccodes
    gid = eccodes.codes_new_from_message(message)
    try:
        geo = [eccodes.codes_get(gid, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees", "jScansPositively")]
        if geo != [1440, 721, 90.0, 0.0, 0]:
            raise ValueError(f"Unexpected GEFS grid {geo}")
        return eccodes.codes_get_values(gid).reshape(721, 1440)
    finally:
        eccodes.codes_release(gid)


def _run(args):
    """Every range's cells from one member of one run, in the units and layout of maloti.providers.gefs. None when NOAA lacks a file."""
    import urllib.error

    from maloti.providers import gefs
    run, member = args
    steps = (6, 12, 18, 24, 30, 36)
    archive = "reforecast" if run.year <= 2019 else "operational"
    want = {}
    for j, h in enumerate(steps):
        want |= {("APCP", "surface", f"{h - 6}-{h} hour acc fcst"): ("precip", j), ("TMP", "2 m above ground", f"{h} hour fcst"): ("temp", j),
                 ("TMIN", "2 m above ground", f"{h - 6}-{h} hour min fcst"): ("tmin", j), ("SPFH" if archive == "reforecast" else "DPT", "2 m above ground", f"{h} hour fcst"): ("hum", j),
                 ("WEASD", "surface", f"{h} hour fcst"): ("swe", j)}
        if member == "c00":
            want |= {("UGRD", "10 m above ground", f"{h} hour fcst"): ("u", j), ("VGRD", "10 m above ground", f"{h} hour fcst"): ("v", j)}
    files = gefs._files(archive, run, member)
    if archive == "operational":
        files = [f"{files[0].rsplit('.f', 1)[0]}.f{h:03d}" for h in steps]
    found = {}
    try:
        for url in files:
            hits = [(a, b, want[v, lev, per]) for a, b, v, lev, per in gefs.parse_index(gefs._get(url + ".idx").decode()) if (v, lev, per) in want]
            for a, b, key in hits:
                field = whole(gefs._get(url, a, b))
                if key[0] == "swe":
                    field = np.minimum(np.where(field == 9999, 0, field), 655)  # sea has no snow field (one corner cell, far from any site); files hold up to 655 mm
                found[key] = {n: field[index(*grid(n))] for n in cfr.RANGES}
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("absent at NOAA:", e.url, flush=True)
            return None
        raise RuntimeError(f"HTTP {e.code} for {e.url}") from None
    if set(want.values()) - set(found):
        raise ValueError(f"{run:%Y-%m-%d} {member}: missing {sorted(set(want.values()) - set(found))[:5]}; no imputation")
    out = {}
    for n, r in cfr.RANGES.items():
        use = [j for j, h in enumerate(steps) if r["last_step"] - 24 <= h <= r["last_step"]]
        got = {k: np.stack([found[k, j][n] for j in use]) for k in {k for k, _ in found} - {"swe"}}
        got["swe"] = np.stack([found["swe", use[0]][n], found["swe", use[-1]][n]])
        if member == "c00":
            got["wind"] = np.hypot(got.pop("u"), got.pop("v"))
        out[n] = {k: gefs._pack(k, v, "specific" if archive == "reforecast" else "dewpoint") for k, v in got.items()}
    return out


def fetch_gefs(winter: int, out: Path, workers: int) -> None:
    from maloti.providers import gefs
    m = cfr.months(winter)
    runs = list(pd.date_range(m[0], m[-1] + pd.offsets.MonthEnd(0)) - pd.Timedelta(days=1))
    if "GEFS_DAYS" in os.environ:
        runs = runs[: int(os.environ["GEFS_DAYS"])]
    jobs = [(r, mem) for r in runs for mem in gefs.MEMBERS]
    data, absent = {n: {} for n in cfr.RANGES}, defaultdict(list)
    with ProcessPoolExecutor(workers) as ex:
        for i, got in enumerate(ex.map(_run, jobs)):
            r, k = divmod(i, len(gefs.MEMBERS))
            if got is None:
                absent[r].append(k)
                continue
            for n, fields in got.items():
                for f, v in fields.items():
                    members = 1 if f == "wind" else len(gefs.MEMBERS)
                    data[n].setdefault(f, np.zeros((len(runs), members, *v.shape), np.uint16))[r, 0 if f == "wind" else k] = v
            if i % 50 == 0:
                print(jobs[i][0].date(), flush=True)
    for r, gone in absent.items():
        have = [k for k in range(len(gefs.MEMBERS)) if k not in gone]
        for n in cfr.RANGES:
            for f, v in data[n].items():
                if f != "wind" and have:
                    v[r, gone] = v[r, have].mean(axis=0).round()
    if len({gefs.archive_for(r.year) if r.year != 2020 else "operational" for r in runs}) != 1:
        raise SystemExit("A winter must come from one archive")
    for n, r in cfr.RANGES.items():
        lats, lons = grid(n)
        meta = dict(source="reforecast" if winter < 2019 else "operational", incomplete_runs=[f"{runs[i]:%Y-%m-%d}" for i in sorted(absent)], hum_kind="specific" if winter < 2019 else "dewpoint",
                    last_step=r["last_step"], lats=lats.tolist(), lons=lons.tolist(), runs=[f"{x:%Y-%m-%d}" for x in runs], licence="NOAA open data; attribution requested")
        np.savez_compressed(out / f"{n}_{winter}.npz", meta=json.dumps(meta), **data[n])
    print(len(runs), "runs,", len(absent), "incomplete")


def search(collection: str, name: str, winter: int, keep) -> list:
    import pystac_client
    from modis_labels_pc import STAC, retry
    s = sites_of(name)
    bbox = [s.longitude.min() - 0.1, s.latitude.min() - 0.1, s.longitude.max() + 0.1, s.latitude.max() + 0.1]
    catalog, items = pystac_client.Client.open(STAC), {}
    for m in cfr.months(winter):
        q = catalog.search(collections=[collection], bbox=bbox, datetime=f"{m:%Y-%m-%d}/{m + pd.offsets.MonthEnd(0):%Y-%m-%d}")
        items |= {i.id: i for i in retry(lambda q=q: list(q.items())) if keep(i)}
    return [items[k] for k in sorted(items)]


def fetch_modis(name: str, winter: int, out: Path, workers: int) -> None:
    from modis_labels_pc import COLLECTION, one_per_tile, read_day, summarise
    from modis_raw_ndsi import BANDS, describe
    s = sites_of(name)
    bands = (*BANDS, "NDSI_Snow_Cover_Basic_QA")
    items = search(COLLECTION, name, winter, lambda i: True)
    for platform in ("terra", "aqua"):
        by_day = defaultdict(list)
        for i in items:
            day = pd.Timestamp(i.properties.get("start_datetime") or i.datetime).tz_localize(None).normalize()
            if i.properties.get("platform", "").lower() == platform and cfr.winter_of([day]).iloc[0] == winter:
                by_day[day].append(i)
        days, geometry = sorted(by_day), {}

        def one(d, by_day=by_day, geometry=geometry):
            v = read_day(one_per_tile(by_day[d]), s, geometry, bands)
            return [{"site_id": k, "date": str(d.date()), **describe(x), **summarise(x)} for k, x in v.items()]
        rows = one(days[0])
        with ThreadPoolExecutor(workers) as ex:
            for got in ex.map(one, days[1:]):
                rows += got
        t = pd.DataFrame(rows)
        t = t[t.n == t.groupby("site_id").n.transform("max")].sort_values(["date", "site_id"])
        if set(s.site_id) - set(t.site_id):
            raise SystemExit("A site has no pixels all winter")
        lab = ["valid_fraction", "snow_pixel_share", "snow_pixel_share_ndsi10"]
        t[["site_id", "date", *lab]].round(5).to_csv(out / f"{name}_labels_{platform}_{winter}.csv.gz", **GZ)
        t.drop(columns=[*lab, "n", "n_pixels"]).round(3).to_csv(out / f"{name}_raw_{platform}_{winter}.csv.gz", **GZ)
        print(name, winter, platform, len(days), "days,", len(t), "rows", flush=True)


def fetch_scenes(kind: str, name: str, winter: int, out: Path, workers: int) -> None:
    """Landsat or Sentinel-2 at every site. A scene that cannot be read is left out by name; more than 2% of them stops the download."""
    import planetary_computer
    import rasterio
    from landsat_c2 import GDAL, PLATFORMS, SCALE, usable
    from landsat_check import read_sites
    from modis_labels_pc import retry
    from pyproj import Transformer
    os.environ.update(GDAL)
    s = sites_of(name)
    if kind == "landsat":
        items = search("landsat-c2-l2", name, winter, lambda i: i.properties.get("platform") in PLATFORMS and {"green", "swir16", "qa_pixel"} <= set(i.assets))
    else:
        items = search("sentinel-2-l2a", name, winter, lambda i: {"SCL", "B03", "B11"} <= set(i.assets))
    names, lost = ("qa_pixel", "green", "swir16") if kind == "landsat" else ("SCL", "B03", "B11"), []

    def one(item):
        def read():
            url = {k: planetary_computer.sign(item.assets[k].href) for k in names}
            with rasterio.open(url[names[0]]) as q, rasterio.open(url[names[1]]) as g, rasterio.open(url[names[2]]) as w:
                e, n = Transformer.from_crs(4326, q.crs, always_xy=True).transform(s.longitude.to_numpy(), s.latitude.to_numpy())
                if kind == "landsat":
                    platform = item.properties["platform"]
                    return read_sites(s, e, n, q, ((g, SCALE), (w, SCALE)), lambda x: usable(x, platform in PLATFORMS[2:]), 1.0, {"date": f"{item.datetime:%Y-%m-%d}", "sensor": platform})
                return sentinel_sites(s, e, n, q, g, w, 1000 if float(item.properties["s2:processing_baseline"]) >= 4 else 0, f"{item.datetime:%Y-%m-%d}")
        try:
            return retry(read, attempts=4, wait=4)
        except Exception as e:
            lost.append(item.id)
            print("left out:", item.id, type(e).__name__, str(e)[-80:], flush=True)
            return []
    rows = []
    with ThreadPoolExecutor(workers) as ex:
        for i, got in enumerate(ex.map(one, items)):
            rows += got
            if i % 200 == 0:
                print(i, "of", len(items), len(rows), flush=True)
    if len(lost) > 0.02 * len(items):
        raise SystemExit(f"{len(lost)} of {len(items)} scenes could not be read")
    d = pd.DataFrame(rows).sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last").sort_values(["date", "site_id"])
    d.round(4).to_csv(out / f"{name}_{kind}_{winter}.csv.gz", **GZ)
    print(name, winter, kind, len(items), "scenes,", len(lost), "left out,", len(d), "site-mornings,", int((d.valid_fraction >= 0.7).sum()), "clear")


def full_size(src, box, px: int) -> np.ndarray:
    """The box at the file's own pixel size. Asking for fewer pixels would use the small preview copies inside the file, and this archive
    makes those by averaging: a preview pixel between snow (class 11) and bare ground (class 5) then reads as cloud (class 8)."""
    from rasterio.windows import from_bounds
    if abs((box[2] - box[0]) / src.res[0] - px) > 1:
        raise ValueError("Unexpected pixel size")
    return src.read(1, window=from_bounds(*box, src.transform), out_shape=(px, px))


def sentinel_sites(s, east, north, scl, green, swir, less: int, date: str) -> list[dict]:
    """As sentinel2_check.scene: 500 m cells, the same cloud classes and the same snow rule."""
    from sentinel2_check import CELLS, CLOUDY, HALF_M, SNOW_GREEN, SNOW_NDSI
    c = (np.arange(CELLS) + 0.5) * 2 * HALF_M / CELLS - HALF_M
    circle, b, k, rows = np.hypot(*np.meshgrid(c, c)) <= HALF_M, scl.bounds, 5, []
    for sid, x, y in zip(s.site_id, east, north, strict=True):
        if not (b.left < x - HALF_M and x + HALF_M < b.right and b.bottom < y - HALF_M and y + HALF_M < b.top):
            continue
        box = (x - HALF_M, y - HALF_M, x + HALF_M, y + HALF_M)
        cls = full_size(scl, box, 300)[2::5, 2::5]  # five class samples across each 500 m cell
        if (cls == 0).all():
            continue
        see = (np.isin(cls, CLOUDY).reshape(CELLS, k, CELLS, k).mean((1, 3)) < 0.2) & circle
        share = np.nan
        if see.any():
            g, w = (np.clip(full_size(f, box, px).astype(float).reshape(CELLS, px // CELLS, CELLS, px // CELLS).mean((1, 3)) - less, 1, None) / 1e4 for f, px in ((green, 600), (swir, 300)))
            share = (((g - w) / (g + w) >= SNOW_NDSI) & (g >= SNOW_GREEN) & see).sum() / circle.sum()
        rows.append({"site_id": sid, "date": date, "valid_fraction": see.sum() / circle.sum(), "snow_share": share})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["sites", "stations", "modis", "landsat", "sentinel", "gefs"])
    ap.add_argument("--range", choices=list(cfr.RANGES))
    ap.add_argument("--winter", type=int)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(argv)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
    if a.what == "sites":
        pick_sites()
    elif a.what == "stations":
        add_stations(a.out)
    elif a.what == "gefs":
        fetch_gefs(a.winter, a.out, a.workers)
    elif a.what == "modis":
        fetch_modis(a.range, a.winter, a.out, a.workers)
    else:
        fetch_scenes("landsat" if a.what == "landsat" else "sentinel2", a.range, a.winter, a.out, a.workers)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
