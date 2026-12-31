"""The places of the snow map: every 0.025 degrees over the range, with the terrain of their 3 km circles worked out as for the 97 sites.

    python scripts/map/places.py --out data/map/places.csv.gz
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
import select_sites  # noqa: E402
from select_sites import ROOT, terrain  # noqa: E402

from maloti import everywhere  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    b = everywhere.BOX
    select_sites.NORTH, select_sites.SOUTH, select_sites.WEST, select_sites.EAST = b["north"], b["south"], b["west"], b["east"]
    dem, x0, y0 = select_sites.mosaic()
    sites, p = pd.read_csv(ROOT / "data" / "practice" / "sites.csv"), everywhere.lattice()
    check = pd.DataFrame([terrain(dem, x0, y0, s.latitude, s.longitude) for s in sites.itertuples()])
    print("largest gap to the sites on record:", (check - sites[check.columns]).abs().max().round(4).to_dict())
    p = pd.concat([p, pd.DataFrame([terrain(dem, x0, y0, s.latitude, s.longitude) for s in p.itertuples()])], axis=1)
    p["site_km"] = np.minimum(everywhere.km(p, sites).min(axis=1), 999)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    p.round(4).to_csv(a.out, index=False, compression={"method": "gzip", "mtime": 0})
    print(len(p), "places ->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
