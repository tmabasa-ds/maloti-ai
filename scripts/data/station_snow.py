"""Days with snow reported by people or sensors at three lower stations, from NOAA's open Global Hourly archive. No login.

    python scripts/data/station_snow.py --out data/practice/station_snow.csv

Winter 2020 has no forecast and the test winters are refused, so neither is fetched.
"""
from __future__ import annotations

import argparse
import io
import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

STATIONS = {"68461099999": "Bethlehem", "68558099999": "Barkly East", "68572099999": "Shaleburn"}
WINTERS = [*range(2000, 2020), *range(2021, 2025)]
MANUAL, AUTOMATIC = {*range(68, 80), *range(83, 87)}, {*range(70, 79), 85, 86, 87}
URL = "https://noaa-global-hourly-pds.s3.amazonaws.com/{year}/{station}.csv"


def snow_days(csv: str) -> pd.DataFrame:
    d = pd.read_csv(io.StringIO(csv), dtype=str, low_memory=False)
    d["date"] = pd.to_datetime(d.DATE).dt.normalize()
    d = d[d.date.dt.month.between(5, 9)]
    snow = pd.Series(False, index=d.index)
    for c in d:
        if re.fullmatch(r"(MW|AW)\d", c):
            snow |= pd.to_numeric(d[c].str.split(",").str[0], errors="coerce").isin(MANUAL if c.startswith("MW") else AUTOMATIC)
    return d[snow].groupby("date").agg(reports=("DATE", "size"), latitude=("LATITUDE", "first"), longitude=("LONGITUDE", "first"), elevation_m=("ELEVATION", "first")).reset_index()


def fetch(job) -> pd.DataFrame:
    station, year = job
    try:
        with urllib.request.urlopen(urllib.request.Request(URL.format(year=year, station=station), headers={"User-Agent": "maloti-research"}), timeout=60) as r:
            return snow_days(r.read().decode()).assign(station=STATIONS[station])
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return pd.DataFrame()
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with ThreadPoolExecutor(12) as ex:
        d = pd.concat(ex.map(fetch, [(s, y) for s in STATIONS for y in WINTERS]), ignore_index=True)
    d = d[["station", "date", "reports", "latitude", "longitude", "elevation_m"]].sort_values(["station", "date"])
    d.to_csv(a.out, index=False)
    print(d.groupby("station").size())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
