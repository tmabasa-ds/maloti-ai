"""Join what the planned run read into one file per input, and stop if too many days are missing. Prints counts of days, never of snow.

    python scripts/blind/pack.py out data/blind
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from maloti import blind

FEWEST_DAYS = 145  # of the 153 in a winter, for Terra and Aqua


def main(src: str, dst: str) -> int:
    out = Path(dst)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "sentinel2", "landsat"):
        t = pd.concat([pd.read_csv(f) for f in sorted(Path(src).glob(f"{name}_*.csv"))], ignore_index=True).sort_values(["date", "site_id"], ignore_index=True)
        days = t.groupby(t.date.str[:4]).date.nunique().to_dict()
        print(name, len(t), "site-days, days by winter:", days)
        if t.duplicated(["site_id", "date"]).any() or set(days) != {str(w) for w in blind.WINTERS}:
            raise SystemExit(f"{name}: a winter is missing or a site-day appears twice")
        if name.startswith(("labels", "raw")):
            if min(days.values()) < FEWEST_DAYS:
                raise SystemExit(f"{name}: too few days")
            t = t[t.groupby("site_id")["n_pixels"].transform("max") == t.n_pixels] if name.startswith("labels") else t  # whole circles only, across months too
        t.to_csv(out / f"{name}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:3]))
