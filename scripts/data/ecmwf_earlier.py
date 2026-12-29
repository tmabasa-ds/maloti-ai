"""ECMWF forecasts for May to September 2007 to 2015, from the TIGGE archive, for docs/SNOWFALL_2_RESULTS.md's open question.

    python scripts/data/ecmwf_earlier.py --cache cache --out-dir ecmwf_earlier --max-wait-min 280

Goes through the same slow queue as `maloti fetch-tigge`, shares its job list (so nothing downloaded or queued is lost) and asks only for what the
snowfall model reads: temperature and precipitation of the control forecast, 00 UTC run, 6 to 30 hours. Finished winters are written as ifs_YYYY.npz
in the layout of `maloti.providers.ai_weather`. Exits with 3 while anything is still queued. Runs on GitHub Actions, which holds the ECMWF key.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import gefs, tigge

YEARS = tuple(range(2007, 2016))
GROUND_DAYS = ("2008-07-01", "2012-07-01")  # one day for each of the two model grids in these years
BASE = {"class": "ti", "expver": "prod", "origin": "ecmf", "type": "cf", "levtype": "sfc", "time": "00:00:00", "grid": "0.25/0.25",
        "area": f"{gefs.LATS[0]}/{gefs.LONS[0]}/{gefs.LATS[-1]}/{gefs.LONS[-1]}"}


def requests() -> list[dict]:
    """One request a winter. ECMWF holds two requests at a time for us, and in December 2026 each waited 7 to 70 hours whatever its size, so nine large
    ones should pass sooner than 45 small ones. That is a guess until the first arrives; `tigge.collect` goes back to months if ECMWF refuses the size.
    Runs of May to September, so target days from 2 May."""
    steps = "/".join(map(str, gefs.STEPS))
    return [dict(BASE, param="167/228228", step=steps, date=f"{y}-05-01/{y}-09-30") for y in YEARS] + [dict(BASE, param="228002", step="0", date=f"{d}/{d}") for d in GROUND_DAYS]


def left_in_queue(cache: Path, ours: list[dict]) -> list[dict]:
    """Requests another job left at ECMWF. They hold places in the queue, so they are collected first."""
    path, mine = cache / "tigge_jobs.json", {tigge.request_key(r) for r in ours}
    jobs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return [j["request"] for h, j in jobs.items() if h not in mine and j.get("request_id") and not (cache / f"tigge_{h}.grib").exists()]


def fields(path: Path) -> dict:
    """{(name, run, step): array on the kept grid}"""
    import eccodes

    out = {}
    with open(path, "rb") as f:
        while (gid := eccodes.codes_grib_new_from_file(f)) is not None:
            try:
                get = lambda k, gid=gid: eccodes.codes_get(gid, k)  # noqa: E731
                lats, lons = (eccodes.codes_get_array(gid, k) for k in ("latitudes", "longitudes"))
                shape = len(gefs.LATS), len(gefs.LONS)
                if not (np.allclose(lats, np.repeat(gefs.LATS, shape[1])) and np.allclose(lons, np.tile(gefs.LONS, shape[0]))):
                    raise ValueError(f"Unexpected grid in {path}")
                out[get("shortName"), pd.Timestamp(str(get("dataDate"))), int(get("endStep"))] = eccodes.codes_get_values(gid).reshape(shape)
            finally:
                eccodes.codes_release(gid)
    return out


def write_winter(paths: list[Path], first: pd.Timestamp, last: pd.Timestamp, out: Path) -> list[str]:
    """One winter in the shared layout. A run with any field missing is listed as absent and left empty, never filled in."""
    got = {k: v for p in paths for k, v in fields(p).items()}
    runs, empty = pd.date_range(first, last), np.full((len(gefs.LATS), len(gefs.LONS)), np.nan)
    temp, total = (np.stack([[got.get((n, r, s), empty) for s in gefs.STEPS] for r in runs]) for n in ("2t", "tp"))
    rain = np.diff(total, axis=1, prepend=0)  # counted from the start of the run
    gone = np.isnan(temp).any(axis=(1, 2, 3)) | np.isnan(rain).any(axis=(1, 2, 3))
    temp[gone], rain[gone] = np.nan, np.nan
    meta = {"source": "ifs", "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": [f"{r:%Y-%m-%d}" for r in runs[gone]], "levels": [], "archive": "TIGGE control forecast, ECMWF, CC BY 4.0"}
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), temp=temp.astype("float32"), precip=rain.astype("float32"))
    return meta["absent"]


def settled(r: dict, jobs: dict) -> list[str]:
    """Keys of the files that make up a request, however often it was split, without the days ECMWF does not have."""
    key = tigge.request_key(r)
    job = jobs.get(key, {})
    if job.get("state") == "split":
        return [k for part in job["parts"] for k in settled(part, jobs)]
    return [] if job.get("state") == "unavailable" else [key]


def write_finished(ours: list[dict], cache: Path, out_dir: Path) -> int:
    """Writes every winter whose requests are all settled. Returns how many files there are."""
    jobs, n = json.loads((cache / "tigge_jobs.json").read_text(encoding="utf-8")), 0
    for r in ours:
        first, last = tigge._dates(r)[0], tigge._dates(r)[-1]
        keys = settled(r, jobs)
        paths = [cache / f"tigge_{k}.grib" for k in keys]
        if not all(p.exists() for p in paths):
            continue
        n += 1
        if r["param"] == "228002":
            out_dir.mkdir(parents=True, exist_ok=True)
            (ground,) = fields(paths[0]).values()
            pd.DataFrame(ground, gefs.LATS, gefs.LONS).to_csv(out_dir / f"ground_{first:%Y}.csv")
        else:
            absent = write_winter(paths, first, last, out_dir / f"ifs_{first:%Y}.npz")
            print(f"{first:%Y}: written, {len(absent)} runs absent", flush=True)
    return n


def main(argv=None, client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=Path("cache"))
    ap.add_argument("--out-dir", type=Path, default=Path("ecmwf_earlier"))
    ap.add_argument("--max-wait-min", type=float, default=280)
    a = ap.parse_args(argv)
    ours = requests()
    result = tigge.collect(left_in_queue(a.cache, ours) + ours, a.cache, os.environ.get("ECMWF_DATASTORES_KEY"), a.max_wait_min, client=client)
    print(f"{write_finished(ours, a.cache, a.out_dir)} of {len(ours)} files ready, {result['pending']} requests waiting", flush=True)
    return 3 if result["pending"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
