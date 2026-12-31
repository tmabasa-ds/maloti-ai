"""The snow map's test, as docs/SNOW_MAP_DESIGN.md says.

    python scripts/map/run.py passes --work W      VIIRS summaries at the places and the sites, from the files of viirs_box.py
    python scripts/map/run.py chances --work W     every model's chance at every place and day
"""
from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import everywhere, live, round8

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
WINTERS = (2025, 2026)
GROUNDS = {"noaa": "gefs", "ecmwf": "gfs"}
CHUNK = 450


def everyone() -> tuple[pd.DataFrame, pd.DataFrame]:
    return pd.read_csv(DATA / "practice" / "sites.csv"), pd.read_csv(DATA / "map" / "places.csv.gz")


_held: dict = {}


def _read_file(job):
    f, work = job
    to = work / "passes" / (f.stem + ".pkl")
    if to.exists():
        return
    sites, places = everyone()
    t = everywhere.passes_of(f, pd.concat([sites, places], ignore_index=True))
    if len(t):  # the reader never sees the rest, so only its answers are kept
        taught = _held.get("t") or _held.setdefault("t", live.load(ROOT / "models" / "live")[0])
        t = round8.measure(taught.reader, t, taught.reader_inputs)
    t.to_pickle(to)


def passes(a) -> None:
    (a.work / "passes").mkdir(exist_ok=True)
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        list(ex.map(_read_file, [(f, a.work) for f in sorted((a.work / "viirs").glob("n2?_*-??.npz"))]))


def readings(work: Path, winter: int) -> pd.DataFrame:
    got = [t for f in sorted((work / "passes").glob(f"*_{winter}-*.pkl")) if len(t := pd.read_pickle(f))]
    r = pd.concat(got, ignore_index=True).assign(date=lambda t: pd.to_datetime(t.date))
    sites, places = everyone()
    return round8.by_day(r, [*sites.site_id, *places.site_id], pd.date_range(f"{winter}-05-01", f"{winter}-09-30"))


def _load(work: Path, winter: int) -> None:
    sites, places = everyone()
    _held.update(t=live.load(ROOT / "models" / "live")[0], read=pd.read_pickle(work / f"read_{winter}.pkl"), sites=sites, places=places,
                 grounds={s: pd.read_csv(DATA / "practice" / f"{g}_orography.csv", index_col=0).to_numpy() for s, g in GROUNDS.items()},
                 ecmwf=aw.load(DATA / "blind" / f"ifs_{winter}.npz", test_winters=True), noaa=DATA / "blind" / f"gefs_{winter}.npz")


def _chunk(k: int) -> pd.DataFrame:
    h = _held
    p = h["sites"] if k < 0 else h["places"].iloc[k * CHUNK:(k + 1) * CHUNK]
    q = everywhere.chances(h["t"], p, h["sites"], h["read"], h["noaa"], h["grounds"], h["ecmwf"])
    return q.astype({c: "float32" for c in q.select_dtypes("float64")})


def chances(a) -> None:
    n = -(-len(everyone()[1]) // CHUNK)
    for w in WINTERS:
        if not (a.work / f"read_{w}.pkl").exists():
            readings(a.work, w).to_pickle(a.work / f"read_{w}.pkl")
        with ProcessPoolExecutor(os.cpu_count(), initializer=_load, initargs=(a.work, w)) as ex:
            got = list(ex.map(_chunk, range(-1, n)))
        pd.concat(got, ignore_index=True).to_pickle(a.work / f"chances_{w}.pkl")
        print(w, sum(map(len, got)), "rows", np.mean([g.maloti.mean() for g in got]), flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["passes", "chances"])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    {"passes": passes, "chances": chances}[a.step](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
