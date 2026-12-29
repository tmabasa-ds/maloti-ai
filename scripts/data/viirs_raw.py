"""What VIIRS measured at the study sites: the satellites that carry on after Terra and Aqua. Development winters only.

NOAA's open buckets on AWS keep the raw sensor files of Suomi NPP, NOAA-20 and NOAA-21, no login. Full winters exist for 2023 and
2024, and part of 2022. For every early afternoon pass this keeps summaries, inside each 3 km circle, of the five 375 m bands: red,
near infrared, shortwave infrared, and the heat seen at 3.7 and 11.5 micrometres. It makes no cloud call and no snow call itself.

    python scripts/data/viirs_raw.py --sat n20 --month 2023-06 --out out/viirs_n20_2023-06.csv
"""
from __future__ import annotations

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from requests.adapters import HTTPAdapter, Retry

ROOT = Path(__file__).resolve().parents[2]
GEO = "VIIRS-IMG-GEO-TC"
BANDS = {"r1": "VIIRS-I1-SDR", "r2": "VIIRS-I2-SDR", "r3": "VIIRS-I3-SDR", "t4": "VIIRS-I4-SDR", "t5": "VIIRS-I5-SDR"}
PERIOD, TILT = 16 * 86400 / 227, np.radians(98.7)  # all three repeat their track after 227 orbits in 16 days
RADIUS_M, REACH_KM, MARGIN_S = 3000.0, 1300.0, 45.0
FIRST_FILL = 65527  # raw counts from here up mean no measurement
BLOCK = 1 << 19
QUANTILES, SHARES = (5, 25, 50, 75, 95), (0.0, 0.1, 0.2, 0.4, 0.6)

web = requests.Session()
web.mount("https://", HTTPAdapter(pool_maxsize=64, max_retries=Retry(6, backoff_factor=1, status_forcelist=(500, 502, 503, 504))))


class Remote:
    """A file on the web that h5py can read in pieces, so that a pass costs one fifth of its full size."""

    def __init__(self, url: str, size: int):
        self.url, self.size, self.at, self.blocks = url, size, 0, {}

    def fetch(self, lo: int, hi: int) -> bytes:
        r = web.get(self.url, headers={"Range": f"bytes={lo}-{hi - 1}"}, timeout=120)
        r.raise_for_status()
        if len(r.content) != hi - lo:
            raise OSError("Short read")
        return r.content

    def read(self, n: int = -1) -> bytes:
        lo, hi = self.at, self.size if n < 0 else min(self.at + n, self.size)
        self.at = hi
        if hi - lo > BLOCK:
            return self.fetch(lo, hi)
        out = b""
        while lo < hi:
            b = lo // BLOCK
            if b not in self.blocks:
                self.blocks[b] = self.fetch(b * BLOCK, min((b + 1) * BLOCK, self.size))
            out += self.blocks[b][lo - b * BLOCK:hi - b * BLOCK]
            lo = min(hi, (b + 1) * BLOCK)
        return out

    def readinto(self, buffer) -> int:
        got = self.read(len(buffer))
        buffer[:len(got)] = got
        return len(got)

    def seek(self, offset: int, whence: int = 0) -> int:
        self.at = offset + (0, self.at, self.size)[whence]
        return self.at

    def tell(self) -> int:
        return self.at


def listing(sat: str, product: str, day: pd.Timestamp) -> dict[str, tuple[str, int]]:
    """Files of one day that start between 09:00 and 14:00 UTC: start time in the name -> (key, size). Empty shells are dropped."""
    out, token = {}, None
    while True:
        r = web.get(f"https://noaa-nesdis-{sat}-pds.s3.amazonaws.com/", timeout=60, params={"list-type": 2, "prefix": f"{product}/{day:%Y/%m/%d}/", **({"continuation-token": token} if token else {})})
        r.raise_for_status()
        for key, size in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", r.text):
            start = re.search(r"_d(\d{8}_t\d{7})", key)
            if start and "0900" <= start[1][10:14] <= "1400" and int(size) > 1e6:
                out[start[1]] = (f"https://noaa-nesdis-{sat}-pds.s3.amazonaws.com/{key}", int(size))
        m = re.search(r"<NextContinuationToken>([^<]+)", r.text)
        if not m:
            return out
        token = m[1]


def began(name: str) -> pd.Timestamp:
    return pd.to_datetime(name[:-1], format="%Y%m%d_t%H%M%S") + pd.Timedelta(milliseconds=100 * int(name[-1]))


def state(geo: tuple[str, int]) -> tuple[float, float, float]:
    """Time (s), phase and longitude of the satellite at the middle of one file."""
    import h5py

    with h5py.File(Remote(*geo), "r") as h:
        g = h[f"All_Data/{GEO}_All"]
        p, v, t = g["SCPosition"][24], g["SCVelocity"][24], g["MidTime"][24]
    u = np.arcsin(np.clip(p[2] / np.linalg.norm(p) / np.sin(TILT), -1, 1))
    return t / 1e6, u if v[2] > 0 else np.pi - u, np.degrees(np.arctan2(p[1], p[0]))


def nearest(at: tuple[float, float, float], start: float, lat: float, lon: float) -> tuple[float, float]:
    """Seconds after `start` (within five hours) at which the satellite, flying north, is nearest the sites on each orbit -> (when, km)."""
    t0, u0, l0 = at
    s = np.arange(0, 5 * 3600, 2.0)
    u = u0 + 2 * np.pi * (start + s - t0) / PERIOD

    def along(x):
        return np.degrees(np.arctan2(np.cos(TILT) * np.sin(x), np.cos(x)))
    la, lo = np.arcsin(np.sin(TILT) * np.sin(u)), np.radians(l0 - along(u0) + along(u) - (start + s - t0) / 240)
    a, b = np.radians(lat), np.radians(lon)
    km = 6371 * np.arccos(np.clip(np.sin(a) * np.sin(la) + np.cos(a) * np.cos(la) * np.cos(lo - b), -1, 1))
    km = np.where(np.cos(u) > 0, km, np.inf)
    low = np.flatnonzero((km < REACH_KM) & (km <= np.roll(km, 1)) & (km < np.roll(km, -1)))
    return s[low], km[low]


def describe(v: dict[str, np.ndarray], angle: float) -> dict:
    ok = np.isfinite(v["r1"]) & np.isfinite(v["r3"]) & (v["r1"] + v["r3"] > 0)
    x = (v["r1"][ok] - v["r3"][ok]) / (v["r1"][ok] + v["r3"][ok])
    out = {"n": len(ok), "has": ok.mean(), "angle": angle, "nd_mean": x.mean(), "nd_std": x.std()}
    out |= {f"nd_p{q}": np.percentile(x, q) for q in QUANTILES} | {f"nd_ge{int(100 * s)}": (x >= s).mean() for s in SHARES}
    for b in BANDS:
        w = v[b][np.isfinite(v[b])]
        out |= {f"{b}_mean": w.mean(), f"{b}_std": w.std(), f"{b}_min": w.min(), f"{b}_max": w.max()} if len(w) else {}
    both = v["t4"] - v["t5"]
    bright = v["r1"][ok] >= 0.3
    return out | {"t45": np.nanmean(both) if np.isfinite(both).any() else np.nan, "bright": bright.mean(), "bright_snow": (bright & (x >= 0.4)).mean()}


def one_file(name: str, files: dict[str, tuple[str, int]], sites: pd.DataFrame) -> list[dict]:
    import h5py

    with h5py.File(Remote(*files[GEO]), "r") as h:
        g = h[f"All_Data/{GEO}_All"]
        lat = g["Latitude"][:]
        if lat.max() < sites.latitude.min() - 0.1 or lat[lat > -200].min() > sites.latitude.max() + 0.1:
            return []
        lon, sat = g["Longitude"][:], g["SCPosition"][24].astype(float)
    hit = (lat > sites.latitude.min() - 0.1) & (lat < sites.latitude.max() + 0.1) & (lon > sites.longitude.min() - 0.1) & (lon < sites.longitude.max() + 0.1)
    if not hit.any():
        return []
    rows, cols = np.flatnonzero(hit.any(1)), np.flatnonzero(hit.any(0))
    box = np.s_[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    lat, lon, hit = lat[box].astype(float), lon[box].astype(float), hit[box]
    v = {}
    for b, product in BANDS.items():
        with h5py.File(Remote(*files[product]), "r") as h:
            g = h[f"All_Data/{product}_All"]
            kind = "Reflectance" if b[0] == "r" else "BrightnessTemperature"
            raw, (scale, add) = g[kind][:][box], g[f"{kind}Factors"][:2]
        v[b] = np.where(raw >= FIRST_FILL, np.nan, raw * float(scale) + float(add))[hit]
    lat, lon, out = lat[hit], lon[hit], []
    for s in sites.itertuples():
        near = np.hypot((lat - s.latitude) * 111_200, (lon - s.longitude) * 111_320 * np.cos(np.radians(s.latitude))) <= RADIUS_M
        if not near.any():
            continue
        w = {b: x[near] for b, x in v.items()}
        if (np.isfinite(w["r1"]) & np.isfinite(w["r3"])).sum() < 10:
            continue
        a, o = np.radians(s.latitude), np.radians(s.longitude)
        up = np.array([np.cos(a) * np.cos(o), np.cos(a) * np.sin(o), np.sin(a)])
        look = sat - up * 6.374e6
        out.append({"site_id": s.site_id, "file": name, **describe(w, float(np.degrees(np.arccos(look @ up / np.linalg.norm(look)))))})
    return out


def read_days(sat: str, days: pd.DatetimeIndex, workers: int = 8) -> pd.DataFrame:
    """One row per site and pass. Empty if the satellite gave nothing."""
    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    lat, lon, epoch = np.mean([sites.latitude.min(), sites.latitude.max()]), np.mean([sites.longitude.min(), sites.longitude.max()]), pd.Timestamp("1958-01-01")

    def files_of(day):
        by = {p: listing(sat, p, day) for p in (GEO, *BANDS.values())}
        return {n: {p: by[p][n] for p in by} for n in sorted(set.intersection(*(set(x) for x in by.values())))}, len(by[GEO])
    with ThreadPoolExecutor(workers) as ex:
        found = dict(zip(days, ex.map(files_of, days), strict=True))
        jobs, last = [], None
        for day in days:  # each day's timing is set from a file of that day, as the satellites are moved now and then
            files, _ = found[day]
            if not files:
                print("no files", day.date(), flush=True)
                continue
            last = state(files[sorted(files)[len(files) // 2]][GEO])
            start = (day + pd.Timedelta(hours=9) - epoch).total_seconds()
            for s, _km in zip(*nearest(last, start, lat, lon), strict=True):
                when = day + pd.Timedelta(hours=9, seconds=float(s))
                jobs += [(n, files[n]) for n in files if began(n) - pd.Timedelta(seconds=MARGIN_S) <= when <= began(n) + pd.Timedelta(seconds=86 + MARGIN_S)]

        def safe(job):
            for i in range(3):
                try:
                    return one_file(*job, sites)
                except (OSError, KeyError, requests.RequestException) as e:
                    if i == 2:
                        print("left out", sat, job[0], type(e).__name__, str(e)[:100], flush=True)
            return []
        print(len(jobs), "files", flush=True)
        rows = [r for got in ex.map(safe, jobs) for r in got]
    if not rows:
        return pd.DataFrame()
    t = pd.DataFrame(rows)
    t["date"], t["sat"], t["pass_utc"] = t.file.str[:4] + "-" + t.file.str[4:6] + "-" + t.file.str[6:8], sat, t.file.str[10:14]
    # a circle cut by the edge of a file is measured in two parts a minute apart: keep the larger. True passes are 100 minutes apart
    minutes = t.pass_utc.str[:2].astype(int) * 60 + t.pass_utc.str[2:].astype(int)
    t = t.assign(minutes=minutes).sort_values(["site_id", "date", "minutes"])
    t["orbit"] = (t.groupby(["site_id", "date"]).minutes.diff() > 20).groupby([t.site_id, t.date]).cumsum()
    t = t.sort_values("n").drop_duplicates(["site_id", "date", "orbit"], keep="last").drop(columns=["orbit", "minutes", "file"])
    return t.sort_values(["date", "pass_utc", "site_id"], ignore_index=True).round(4)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sat", choices=["snpp", "n20", "n21"], required=True)
    when = ap.add_mutually_exclusive_group(required=True)
    when.add_argument("--month")
    when.add_argument("--day", help="one day only")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--days", type=int, default=31)
    a = ap.parse_args(argv)
    days = pd.DatetimeIndex([a.day]) if a.day else pd.date_range(f"{a.month}-01", pd.Timestamp(f"{a.month}-01") + pd.offsets.MonthEnd(0))[:a.days]
    if days.max().year >= 2025:
        raise SystemExit("2025 and later are test winters. This script never reads them.")
    t = read_days(a.sat, days, a.workers)
    if t.empty:
        raise SystemExit("No pass over the sites")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    t.to_csv(a.out, index=False)
    print(len(t), "site passes on", t.date.nunique(), "days ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
