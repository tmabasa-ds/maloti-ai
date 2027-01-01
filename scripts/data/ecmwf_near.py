"""ECMWF's main forecast for the snow map two and three days ahead (docs/SNOW_MAP_FRESH_DESIGN.md): rain and temperature every six hours to hour 78,
and the air at 850, 700 and 500 hPa at hours 42, 54, 66 and 78.

    python scripts/data/ecmwf_near.py --year 2021 --out F      -> F/ifs_near_2021.npz, F/air_near_2021.npz
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gefs_near  # noqa: E402, F401  (one kept connection a worker, and hours that stop at 78)
import leads_ecmwf  # noqa: E402

from maloti.providers import gefs, upper  # noqa: E402

AIR_STEPS = (42, 54, 66, 78)


def air(run: pd.Timestamp) -> np.ndarray:
    """[field, level, step, lat, lon] at `AIR_STEPS`; a gap where the archive has no such run."""
    try:
        if run.year > 2022:
            return upper.pack(upper.ecmwf(run, 0, AIR_STEPS)[None])[0]
        from numcodecs import Blosc

        at, out, rows = int((run - pd.Timestamp("2016-01-01")) / pd.Timedelta(hours=12)), [], [upper.WB2_LEVELS.index(k) for k in upper.LEVELS]
        for name in upper.WB2_NAMES:  # steps 0 to 42 hours in the first file, 48 to 90 in the second
            a = np.concatenate([np.frombuffer(Blosc().decode(gefs._get(f"{upper.WB2}/{name}/{at}.{c}.0.0.0")), "<f4").reshape(8, 13, 240, 121) for c in (0, 1)])
            out.append(upper.at_points(a[[h // 6 for h in AIR_STEPS]][:, rows].transpose(1, 0, 3, 2), -90, 1.5, 0, 1.5) / (9.80665 if name == "geopotential" else 1))
        return upper.pack(np.stack(out)[None])[0]
    except OSError as e:
        if getattr(e, "code", None) != 404:
            raise RuntimeError(f"{run.date()}: {e}") from None
        return np.full((5, 3, len(AIR_STEPS), len(upper.LATS), len(upper.LONS)), upper.GAP, "int16")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit-days", type=int)
    a = ap.parse_args(argv)
    leads_ecmwf.STEPS = (*gefs.STEPS, *gefs.FAR_STEPS)
    limit = ["--limit-days", str(a.limit_days)] if a.limit_days else []
    leads_ecmwf.main(["--year", str(a.year), "--out", str(a.out / f"ifs_near_{a.year}.npz"), "--workers", str(a.workers), *limit])
    runs = upper.runs_of(a.year)[:a.limit_days]
    with ProcessPoolExecutor(a.workers) as ex:
        got = np.stack(list(ex.map(air, runs)))
    np.savez_compressed(a.out / f"air_near_{a.year}.npz", **{f"w{a.year}": got})
    print(f"air {a.year}: {len(runs)} runs, {int((got[:, 0, 0, 0, 0, 0] == upper.GAP).sum())} absent", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
