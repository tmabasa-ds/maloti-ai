"""Put the downloaded pieces of the cloud-fault data together, one file per range and kind. Prints row counts only.

    python scripts/data/cloud_fault_pack.py --pieces DIR
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import cloud_fault_ranges as cfr  # noqa: E402
from cloud_fault_fetch import GZ  # noqa: E402

EVERY = tuple(range(2002, 2024))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pieces", type=Path, required=True)
    ap.add_argument("--only", help="put together this kind alone; the others are already in data/cloudfault")
    a = ap.parse_args(argv)
    for name in cfr.RANGES:
        sites = set(pd.read_csv(cfr.DATA / f"{name}_sites.csv.gz").site_id)
        for kind in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "landsat", "sentinel2"):
            if a.only and kind != a.only:
                continue
            parts = [pd.read_csv(a.pieces / f"{name}_{kind}_{w}.csv.gz") for w in (cfr.SENTINEL_WINTERS if kind == "sentinel2" else EVERY)]
            d = pd.concat(parts, ignore_index=True)
            if d.duplicated(["site_id", "date"]).any() or not set(d.site_id) <= sites or d.date.max() >= "2025":
                raise SystemExit(f"{name} {kind}: rows repeat, or do not belong")
            d.to_csv(cfr.DATA / f"{name}_{kind}.csv.gz", **GZ)
            print(name, kind, len(d), "rows,", d.site_id.nunique(), "sites")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
