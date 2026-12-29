"""Download winters of published AI and physics forecasts for the study region.

    python scripts/data/ai_weather_fetch.py --source graphcast_gfs --years 2022 2023 2024 --out-dir /path
"""
from __future__ import annotations

import argparse
from pathlib import Path

from maloti.providers import ai_weather


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", choices=ai_weather.SOURCES, required=True)
    ap.add_argument("--years", type=int, nargs="+", required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--limit-days", type=int, default=None)
    a = ap.parse_args(argv)
    for y in a.years:
        ai_weather.fetch(a.source, y, a.out_dir / f"{a.source}_{y}.npz", a.workers, a.limit_days)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
