"""Save the height of the GEFSv12 model ground at the kept grid cells (one field, the same for both archives).

    python scripts/data/gefs_orography.py --out data/practice/gefs_orography.csv
"""
from __future__ import annotations

import argparse

import pandas as pd

from maloti.providers import gefs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    url = f"{gefs.REFORECAST}/2016/2016081000/c00/Days%3A1-10/hgt_sfc_2016081000_c00.grib2"
    first, last = gefs.parse_index(gefs._get(url + ".idx").decode())[0][:2]
    pd.DataFrame(gefs.crop(gefs._get(url, first, last)).round(1), index=pd.Index(gefs.LATS, name="latitude"), columns=gefs.LONS).to_csv(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
