"""ECMWF's main forecast, 00 UTC, hours 6 to 126, for the rival in docs/LEAD_TIMES_DESIGN.md. Rain and temperature only.

    python scripts/data/leads_ecmwf.py --year 2021 --out leads/ifs_2021.npz
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import ai_weather as aw
from maloti.providers import gefs

STEPS = (*gefs.STEPS, *gefs.FAR_STEPS)


def _run(run):
    try:
        got = aw._ecmwf_job(("ifs", run, 0, STEPS))
        return {k: got[k] for k in ("precip", "temp")}
    except aw.urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise RuntimeError(f"HTTP {e.code} for {e.url}") from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit-days", type=int)
    a = ap.parse_args(argv)
    runs = pd.date_range(f"{a.year}-04-30", f"{a.year}-09-29")[:a.limit_days]
    if a.year <= 2022:
        got = aw.fetch_wb2("ifs", runs, a.workers, STEPS)
        data, absent = {k: got[k] for k in ("precip", "temp")}, []
    else:
        with ProcessPoolExecutor(a.workers) as ex:
            got = list(ex.map(_run, runs))
        absent = [i for i, g in enumerate(got) if g is None]
        blank = {k: np.full_like(v, np.nan) for k, v in next(g for g in got if g is not None).items()}
        data = {k: np.stack([(g or blank)[k] for g in got]) for k in blank}
    meta = {"source": "ifs", "steps": STEPS, "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": [f"{runs[i]:%Y-%m-%d}" for i in absent]}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, meta=json.dumps(meta), **{k: v.astype("float32") for k, v in data.items()})
    print(a.out.name, len(runs), "runs, absent", meta["absent"], {k: (v.shape, float(np.nanmin(v)), float(np.nanmax(v))) for k, v in data.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
