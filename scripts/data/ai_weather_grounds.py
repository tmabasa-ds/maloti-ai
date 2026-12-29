"""Save the height of NOAA GFS's and ECMWF's model ground at the kept grid cells. ECMWF's is worked out from its surface pressure
and the heights of its pressure levels, because WeatherBench 2 does not store it.

    python scripts/data/ai_weather_grounds.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from numcodecs import Blosc

from maloti.providers import ai_weather, gefs

DATA = Path(__file__).resolve().parents[2] / "data" / "practice"


def gfs_ground() -> np.ndarray:
    url = f"{ai_weather.GFS}/gfs.20220701/00/atmos/gfs.t00z.pgrb2.0p25.f006"
    first, last = next((a, b) for a, b, var, level, _ in gefs.parse_index(gefs._get(url + ".idx").decode()) if (var, level) == ("HGT", "surface"))
    return gefs.crop(gefs._get(url, first, last))


def ecmwf_ground() -> np.ndarray:
    chunk = lambda name, key: np.frombuffer(Blosc().decode(gefs._get(f"{ai_weather.HRES}/{name}/{key}")), {"level": "<i4"}.get(name, "<f4"))  # noqa: E731
    lat, level = chunk("latitude", 0), chunk("level", 0)
    rows = 720 - ai_weather.ROWS if lat[0] < 0 else ai_weather.ROWS
    out = []
    for day in ("2022-05-10", "2022-06-10", "2022-07-10", "2022-08-10", "2022-09-10"):
        t = int((pd.Timestamp(day) - pd.Timestamp("2016-01-01")) / pd.Timedelta(hours=12))
        pick = lambda a: a.reshape(-1, 721, 1440)[:, rows][:, :, ai_weather.COLS]  # noqa: E731
        sp, z = pick(chunk("surface_pressure", f"{t}.1.0.0"))[0] / 100, pick(chunk("geopotential", f"{t}.1.0.0.0")) / 9.80665
        order = np.argsort(level)
        out.append([[np.interp(np.log(sp[i, j]), np.log(level[order]), z[order, i, j]) for j in range(sp.shape[1])] for i in range(sp.shape[0])])
    print("spread between days, m:", np.std(out, axis=0).max().round(1))
    return np.mean(out, axis=0)


def main() -> int:
    for name, f in {"gfs": gfs_ground(), "ecmwf": ecmwf_ground()}.items():
        pd.DataFrame(f.round(1), index=pd.Index(gefs.LATS, name="latitude"), columns=gefs.LONS).to_csv(DATA / f"{name}_orography.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
