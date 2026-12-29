"""WeatherNext 2 (FGN), Google DeepMind's successor to GenCast, winter 2022 from WeatherBench 2 (open, CC BY 4.0), in the layout of `ai_weather`:
00 UTC run, steps 6 to 30, the first members of 64. Each file on the server holds all members of one step, so only the needed blocks are read."""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import ai_weather as aw
from maloti.providers import gefs

STORE = "https://storage.googleapis.com/weatherbench2/datasets/fgn/2022-1440x721.zarr"
YEAR, MEMBERS = 2022, 32
FIELDS = {"precip": ("total_precipitation_6hr", 1000), "temp": ("2m_temperature", 1)}


def chunk(name: str, run: pd.Timestamp, step: int) -> str:
    return f"{STORE}/{name}/{int((run - pd.Timestamp(f'{YEAR}-01-01')) / pd.Timedelta(hours=6))}.0.{step // 6 - 1}.0.0"


def _member(job) -> np.ndarray:
    url, member, south_first = job
    rows = 720 - aw.ROWS if south_first else aw.ROWS
    top, n = int(rows.min()), len(rows)
    return aw.blosc_part(url, (member * 721 + top) * 1440, n * 1440).reshape(n, 1440)[rows - top][:, aw.COLS]


def _axis(name: str, kind: str) -> np.ndarray:
    from numcodecs import Blosc

    return np.frombuffer(Blosc().decode(gefs._get(f"{STORE}/{name}/0")), kind)


def fetch(out: Path, workers: int = 48) -> dict:
    lat, lon, lead = _axis("lat", "<f4"), _axis("lon", "<f4"), _axis("prediction_timedelta", "<i8")
    if abs(lat[0]) != 90 or lon[0] != 0 or list(lead[:5]) != list(gefs.STEPS):
        raise ValueError("Unexpected WeatherNext 2 grid or steps")
    runs, data = pd.date_range(f"{YEAR}-04-30", f"{YEAR}-09-29"), {}
    with ProcessPoolExecutor(workers) as ex:
        for ours, (name, scale) in FIELDS.items():
            jobs = [(chunk(name, r, h), m, bool(lat[0] < 0)) for r in runs for h in gefs.STEPS for m in range(MEMBERS)]
            got = np.stack(list(ex.map(_member, jobs, chunksize=8))) * scale
            data[ours] = got.reshape(len(runs), 5, MEMBERS, len(gefs.LATS), len(gefs.LONS)).transpose(0, 2, 1, 3, 4).astype("float32")
            print(ours, "done", flush=True)
    if any(np.isnan(v).any() for v in data.values()) or not 200 < data["temp"].min() < data["temp"].max() < 330:
        raise ValueError("WeatherNext 2: missing or impossible values")
    meta = {"source": "fgn", "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": [], "levels": []}
    np.savez_compressed(out, meta=json.dumps(meta), **data)
    return {k: [float(v.min()), float(v.mean()), float(v.max())] for k, v in data.items()}


if __name__ == "__main__":
    import sys

    print(fetch(Path(sys.argv[1])))
