"""NOAA's and ECMWF's forecasts for the test winters, 00 UTC runs. Forecasts only: no satellite image and no snow observation.

    python scripts/blind/forecasts.py --source gefs --year 2025 --out-dir /path      (gefs, ifs or ens)
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import blind
from maloti.providers import ai_weather, gefs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", choices=["gefs", "ifs", "ens"], required=True)
    ap.add_argument("--year", type=int, choices=[2024, *blind.WINTERS], required=True)  # 2024 only to check this script against files already held
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit-days", type=int)
    a = ap.parse_args(argv)
    out = a.out_dir / f"{a.source}_{a.year}.npz"
    if a.source == "gefs":
        meta = gefs.fetch_season(a.year, (5, 9), out, a.workers, a.limit_days)
        print(out.name, len(meta["runs"]), "runs, incomplete:", meta["incomplete_runs"])
        return 0
    runs = pd.date_range(f"{a.year}-04-30", f"{a.year}-09-29")[:a.limit_days]
    with ProcessPoolExecutor(a.workers) as ex:
        got = list(ex.map(ai_weather._try, [(a.source, r) for r in runs]))
    blank = {k: np.full_like(v, np.nan) for k, v in next(g for g in got if g is not None).items()}
    absent = [f"{r:%Y-%m-%d}" for r, g in zip(runs, got, strict=True) if g is None]
    meta = {"source": a.source, "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": absent, "levels": ai_weather.LEVELS}
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), **{k: np.stack([(g or blank)[k] for g in got]).astype("float32") for k in blank})
    print(out.name, len(runs), "runs, absent:", absent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
