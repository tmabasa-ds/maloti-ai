"""Join the per-winter label files into one small file: data/practice/labels.csv.gz plus the days with no satellite pass.

    python scripts/data/pack_labels.py out data/practice [labels_aqua]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

COLUMNS = ["site_id", "date", "valid_fraction", "snow_pixel_share", "snow_pixel_share_ndsi10", "n_pixels", "ndsi_threshold"]


def main(src: str, dst: str, name: str = "labels") -> int:
    files = sorted(Path(src).glob("labels_[0-9][0-9][0-9][0-9].csv"))
    if not files:
        raise SystemExit(f"No label files in {src}")
    df = pd.concat([pd.read_csv(f)[COLUMNS] for f in files], ignore_index=True).sort_values(["date", "site_id"])
    if df.duplicated(["site_id", "date"]).any():
        raise SystemExit("Duplicate site-days")
    per_winter = df.groupby(df.date.str[:4]).size()
    if name == "labels" and per_winter.min() < 0.7 * per_winter.max():
        raise SystemExit(f"A winter has far fewer site-days than the others, so something went wrong upstream: {per_winter.to_dict()}")
    out = Path(dst)
    df.round(5).to_csv(out / f"{name}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    missing = {f.stem.split("_")[1]: json.loads(f.with_suffix(".missing.json").read_text(encoding="utf-8")) for f in files}
    (out / f"{name}.missing.json").write_text(json.dumps(missing, indent=1), encoding="utf-8")
    print(f"{len(df)} site-days from {len(files)} winters; days with no pass: {({y: len(d) for y, d in missing.items()})}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:4]))
