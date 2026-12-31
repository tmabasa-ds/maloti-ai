"""Height and slope of every 500 m cell of the snow map, and a finer height grid for drawing.

    python scripts/map/cells.py --out data/map/cells.npz --draw W/relief.npz

Same elevation tiles as scripts/data/select_sites.py. `height` is the mean of 100 m samples; `slope` their mean slope in degrees; `north` and `east`
the mean slope (as rise over run) towards north and east, so a positive `north` is ground that faces north, towards the winter sun.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
import select_sites  # noqa: E402

from maloti.everywhere import BOX, CELL_M, EAST0, NORTH0, NX, NY  # noqa: E402

FINE_M = 100


def main(argv=None) -> int:
    from pyproj import Transformer
    from scipy.ndimage import map_coordinates

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--draw", type=Path, required=True)
    a = ap.parse_args(argv)
    select_sites.NORTH, select_sites.SOUTH, select_sites.WEST, select_sites.EAST = BOX["north"] + 0.05, BOX["south"] - 0.05, BOX["west"], BOX["east"] + 0.05
    dem, x0, y0 = select_sites.mosaic()
    k = CELL_M // FINE_M
    n = NORTH0 - (np.arange(NY * k) + 0.5) * FINE_M
    z = np.empty((NY * k, NX * k), "float32")
    back = Transformer.from_crs(32735, 4326, always_xy=True)
    e = EAST0 + (np.arange(NX * k) + 0.5) * FINE_M
    for i in range(0, len(n), 200):
        ee, nn = np.meshgrid(e, n[i:i + 200])
        lon, lat = back.transform(ee, nn)
        fx, fy = select_sites.tile_xy(lat, lon)
        z[i:i + 200] = map_coordinates(dem, [(fy - y0) * 256 - 0.5, (fx - x0) * 256 - 0.5], order=1, mode="nearest")
    down, right = np.gradient(z, FINE_M)  # rise towards the south, towards the east
    mean = lambda v: v.reshape(NY, k, NX, k).mean((1, 3)).astype("float32")  # noqa: E731
    np.savez_compressed(a.out, height=mean(z).round(1), slope=mean(np.degrees(np.arctan(np.hypot(down, right)))).round(2), north=mean(down).round(4), east=mean(-right).round(4))
    np.savez(a.draw, z=z)
    print("cells", mean(z).min(), "to", mean(z).max(), "m")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
