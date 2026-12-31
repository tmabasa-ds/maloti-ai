"""Every VIIRS pixel over the whole range, pass by pass, as the sensor files hold it. One file per day and satellite.

    python scripts/map/viirs_box.py --sat n20 --from 2025-05-01 --to 2025-09-30 --out W/viirs

The same passes, bands and factors as scripts/data/viirs_raw.py, which keeps summaries at the 97 sites only. A day already there is skipped.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
import viirs_raw as v  # noqa: E402

from maloti.everywhere import BOX  # noqa: E402

PAD = 0.05


def one_file(name: str, files: dict[str, tuple[str, int]]) -> dict | None:
    import h5py

    south, north, west, east = BOX["south"] - PAD, BOX["north"] + PAD, BOX["west"] - PAD, BOX["east"] + PAD
    with h5py.File(v.Remote(*files[v.GEO]), "r") as h:
        g = h[f"All_Data/{v.GEO}_All"]
        lat = g["Latitude"][:]
        if lat.max() < south or lat[lat > -200].min() > north:
            return None
        lon, sat = g["Longitude"][:], g["SCPosition"][24].astype(float)
    hit = (lat > south) & (lat < north) & (lon > west) & (lon < east)
    if not hit.any():
        return None
    rows, cols = np.flatnonzero(hit.any(1)), np.flatnonzero(hit.any(0))
    box = np.s_[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    out = {"lat": lat[box][hit[box]].astype("float32"), "lon": lon[box][hit[box]].astype("float32"), "sat": sat}

    def band(b):
        with h5py.File(v.Remote(*files[v.BANDS[b]]), "r") as h:
            g = h[f"All_Data/{v.BANDS[b]}_All"]
            kind = "Reflectance" if b[0] == "r" else "BrightnessTemperature"
            return b, g[kind][:][box][hit[box]], g[f"{kind}Factors"][:2].astype(float)
    with ThreadPoolExecutor(5) as ex:
        for b, raw, factors in ex.map(band, v.BANDS):
            out |= {b: raw, f"{b}_f": factors}
    return out


def files_of(sat: str, day: pd.Timestamp) -> list[tuple[str, dict]]:
    """The day's files whose time says that they may hold the range."""
    with ThreadPoolExecutor(6) as ex:
        by = dict(zip((v.GEO, *v.BANDS.values()), ex.map(lambda p: v.listing(sat, p, day), (v.GEO, *v.BANDS.values())), strict=True))
    files = {n: {p: by[p][n] for p in by} for n in sorted(set.intersection(*(set(x) for x in by.values())))}
    if not files:
        return []
    at = v.state(files[sorted(files)[len(files) // 2]][v.GEO])
    start = (day + pd.Timedelta(hours=9) - pd.Timestamp("1958-01-01")).total_seconds()
    jobs = []
    for s, _km in zip(*v.nearest(at, start, (BOX["south"] + BOX["north"]) / 2, (BOX["west"] + BOX["east"]) / 2), strict=True):
        when = day + pd.Timedelta(hours=9, seconds=float(s))
        jobs += [(n, files[n]) for n in files if v.began(n) - pd.Timedelta(seconds=v.MARGIN_S) <= when <= v.began(n) + pd.Timedelta(seconds=86 + v.MARGIN_S)]
    return jobs


def read_day(sat: str, day: pd.Timestamp, out: Path) -> str:
    to = out / f"{sat}_{day:%Y-%m-%d}.npz"
    if to.exists():
        return "there"
    jobs = files_of(sat, day)

    def safe(job):
        for i in range(3):
            try:
                return job[0], one_file(*job)
            except (OSError, KeyError, requests.RequestException) as e:
                if i == 2:
                    print("left out", sat, job[0], type(e).__name__, str(e)[:100], flush=True)
        return job[0], None
    with ThreadPoolExecutor(4) as ex:
        got = [(n, g) for n, g in ex.map(safe, jobs) if g is not None]
    part = to.with_suffix(".part.npz")
    np.savez(part, names=np.array([n for n, _ in got]), **{f"{i}_{k}": x for i, (_, g) in enumerate(got) for k, x in g.items()})
    part.rename(to)
    return f"{len(got)} files"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sat", choices=["n20", "n21"], required=True)
    ap.add_argument("--from", dest="first", required=True)
    ap.add_argument("--to", dest="last", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    for day in pd.date_range(a.first, a.last):
        print(day.date(), read_day(a.sat, day, a.out), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
