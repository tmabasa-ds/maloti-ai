"""Download one winter of GEFSv12 next-day forecasts for the study region.

    python scripts/data/gefs_season.py --year 2016 --out data/practice/gefs/gefs_2016.npz

Sealed test seasons are refused: development work never needs them, and leaving them out keeps the line easy to check.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from maloti.providers import gefs

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit-days", type=int, default=None)
    a = ap.parse_args(argv)
    proto = json.loads((ROOT / "protocol" / "protocol.json").read_text(encoding="utf-8"))
    if a.year in {int(s["test_year"]) for s in proto["splits"]["stages"]} or a.year >= 2025:
        raise SystemExit(f"{a.year} is a sealed test season or later.")
    meta = gefs.fetch_season(a.year, tuple(proto["endpoint"]["season_months"]), Path(a.out), a.workers, a.limit_days)
    print(f"{len(meta['runs'])} runs -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
