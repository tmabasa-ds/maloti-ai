"""NOAA's 06 UTC forecast laid over the 00 UTC one, for an outlook made in the afternoon. Development winters only.

    python scripts/data/gefs_later.py --year 2023 --early gefs_2023.npz --out later/gefs_2023.npz

The 06 UTC run covers four of the five 6-hour periods the 00 UTC run is used for. Those four, and the snow on the ground at the end,
are replaced; the first period stays. The file has the same shape, so every feature is worked out in the same way.
"""
from __future__ import annotations

import argparse
import json
import urllib.error
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import gefs

STEPS = (6, 12, 18, 24)
KEEP = {"precip": slice(1, 5), "temp": slice(1, 5), "tmin": slice(1, 5), "hum": slice(1, 5), "wind": slice(1, 5)}


def member(job):
    """None when NOAA does not hold one of the files."""
    run, name = job
    want = {k: v for k, v in gefs.wanted(name).items() if v[0] != "swe" and v[1] < len(STEPS)} | {("WEASD", "surface", "24 hour fcst"): ("swe", 0)}
    file, found = "gec00" if name == "c00" else f"ge{name}", {}
    try:
        for h in STEPS:
            url = f"{gefs.OPERATIONAL}/gefs.{run:%Y%m%d}/06/atmos/pgrb2sp25/{file}.t06z.pgrb2s.0p25.f{h:03d}"
            for first, last, var, level, period in gefs.parse_index(gefs._get(url + ".idx").decode()):
                if (var, level, period) in want:
                    found[want[var, level, period]] = gefs.crop(gefs._get(url, first, last))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("absent at NOAA:", e.url, flush=True)
            return None
        raise RuntimeError(f"HTTP {e.code} for {e.url}") from None
    if missing := set(want.values()) - set(found):
        raise ValueError(f"{run:%Y-%m-%d} {name}: missing {sorted(missing)}")
    out = {k: np.stack([found[k, j] for j in range(len(STEPS))]) for k in ("precip", "temp", "tmin", "hum")} | {"swe": found["swe", 0]}
    if name == "c00":
        out["wind"] = np.hypot(*(np.stack([found[k, j] for j in range(len(STEPS))]) for k in "uv"))
    return {k: gefs._pack(k, v, "dewpoint") for k, v in out.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--early", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args(argv)
    if not 2021 <= a.year <= 2024:
        raise SystemExit("Only 2021 to 2024: earlier winters have no 06 UTC run, later ones are test winters.")
    with np.load(a.early) as z:
        meta, data = json.loads(str(z["meta"])), {k: z[k].copy() for k in gefs.SHAPES}
    runs, kept = pd.to_datetime(meta["runs"]), []
    if set(runs.year) != {a.year}:
        raise SystemExit("The forecast file is for another winter")
    with ProcessPoolExecutor(a.workers) as ex:
        got = list(ex.map(member, [(r, m) for r in runs for m in gefs.MEMBERS], chunksize=5))
    for i, r in enumerate(runs):
        block = got[i * len(gefs.MEMBERS):(i + 1) * len(gefs.MEMBERS)]
        if any(b is None for b in block):  # this day keeps the 00 UTC run, for every model alike
            kept.append(f"{r:%Y-%m-%d}")
            continue
        for m, b in enumerate(block):
            for k, v in b.items():
                if k == "swe":
                    data[k][i, m, 1] = v
                else:
                    data[k][i, 0 if k == "wind" else m, KEEP[k]] = v
    a.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(a.out, meta=json.dumps(meta | {"later_run": "06 UTC", "kept_early_run": kept}), **data)
    print(len(runs) - len(kept), "days with the later run,", kept, "->", a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
