"""ERA5, ECMWF's reconstruction of past weather, from WeatherBench 2 (open, no login), in the layout of `ai_weather`. It is not a forecast: it has seen
the observations of the day. A "run" here only names the day before, so that the hours match a 00 UTC forecast's steps 6 to 30."""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import ai_weather as aw
from maloti.providers import gefs

STORE = "https://storage.googleapis.com/weatherbench2/datasets/era5/1959-2023_01_10-wb13-6h-1440x721.zarr"
WINTERS = (*range(2000, 2020), 2021, 2022)
FIELDS = {"precip": ("total_precipitation_6hr", 1000), "temp": ("2m_temperature", 1)}


def place(run: pd.Timestamp, step: int) -> int:
    """Position in the store, which has one field every 6 hours from 1959."""
    return int((run + pd.Timedelta(hours=step) - pd.Timestamp("1959-01-01")) / pd.Timedelta(hours=6))


def _field(url: str) -> np.ndarray:
    top = int(aw.ROWS.min())
    return aw.blosc_part(url, top * 1440, len(aw.ROWS) * 1440).reshape(len(aw.ROWS), 1440)[aw.ROWS - top][:, aw.COLS]


def ground() -> np.ndarray:
    return _field(f"{STORE}/geopotential_at_surface/0.0") / 9.80665


def _starts_in_the_north() -> bool:
    from numcodecs import Blosc

    return np.frombuffer(Blosc().decode(gefs._get(f"{STORE}/latitude/0")), "<f4")[0] == 90


def fetch(year: int, out: Path, workers: int = 32) -> None:
    if year not in WINTERS:
        raise ValueError(f"ERA5 {year} is a sealed test season, later, or not used")
    if not _starts_in_the_north():
        raise ValueError("Unexpected ERA5 grid")
    runs, data = pd.date_range(f"{year}-04-30", f"{year}-09-29"), {}
    with ThreadPoolExecutor(workers) as ex:
        for ours, (name, scale) in FIELDS.items():
            urls = [f"{STORE}/{name}/{place(r, h)}.0.0" for r in runs for h in gefs.STEPS]
            data[ours] = (np.stack(list(ex.map(_field, urls))) * scale).reshape(len(runs), len(gefs.STEPS), len(gefs.LATS), len(gefs.LONS)).astype("float32")
    if any(np.isnan(v).any() for v in data.values()) or data["precip"].min() < -0.01:
        raise ValueError(f"ERA5 {year}: missing or impossible values")
    data["precip"] = np.maximum(data["precip"], 0)
    meta = {"source": "era5", "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": [], "levels": []}
    np.savez_compressed(out, meta=json.dumps(meta), **data)
