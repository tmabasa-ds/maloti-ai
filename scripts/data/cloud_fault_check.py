"""Is Sentinel-2's class layer read correctly from Microsoft Planetary Computer? The same window, read shrunk (which uses the file's
small preview copies) and read at full size, on scenes whose copy at another archive shows no cloud. Prints class shares only.

    python scripts/data/cloud_fault_check.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))

CASES = [("atlas", "atlas079", "2022-12-19"), ("atlas", "atlas097", "2022-12-19"), ("basin", "basin031", "2022-12-24"), ("basin", "basin087", "2021-03-01")]


def main() -> int:
    import cloud_fault_ranges as cfr
    import planetary_computer
    import pystac_client
    import rasterio
    from modis_labels_pc import STAC
    from pyproj import Transformer
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    for name, sid, day in CASES:
        s = pd.read_csv(cfr.DATA / f"{name}_sites.csv.gz").set_index("site_id").loc[sid]
        q = pystac_client.Client.open(STAC).search(collections=["sentinel-2-l2a"], intersects={"type": "Point", "coordinates": [s.longitude, s.latitude]}, datetime=day)
        for i in q.items():
            with rasterio.open(planetary_computer.sign(i.assets["SCL"].href)) as f:
                x, y = Transformer.from_crs(4326, f.crs, always_xy=True).transform(s.longitude, s.latitude)
                w = from_bounds(x - 3000, y - 3000, x + 3000, y + 3000, f.transform)
                shrunk, full = f.read(1, window=w, out_shape=(60, 60), resampling=Resampling.nearest), f.read(1, window=w)
                def share(a):
                    return {int(k): round(float((a == k).mean()), 2) for k in np.unique(a)}
                print(sid, i.id, "previews", f.overviews(1), f.tags(ns="IMAGE_STRUCTURE").get("OVERVIEW_RESAMPLING"), "\n  shrunk", share(shrunk), "\n  full  ", share(full), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
