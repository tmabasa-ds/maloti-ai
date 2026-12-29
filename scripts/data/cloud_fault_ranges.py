"""The ranges of the cloud-fault test (docs/CLOUD_FAULT_DESIGN.md), and how to load their data once it is fetched."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "cloudfault"
# north, south, west, east; the last forecast hour is the latest six-hourly step at least an hour before Terra passes (10:30 local time)
RANGES = {"atlas": {"name": "High Atlas, Morocco", "box": (33.0, 30.5, -9.0, -4.0), "last_step": 30},
          "zagros": {"name": "Central Zagros, Iran", "box": (33.8, 31.0, 49.0, 52.0), "last_step": 30},
          "basin": {"name": "Great Basin, Nevada and Utah", "box": (41.0, 37.5, -117.5, -114.0), "last_step": 36}}
SITES = 100
MONTHS = 5  # November to March; a winter carries the year it starts in
FORECAST_WINTERS = (*range(2002, 2019), 2020, 2021, 2022, 2023)  # no single-version forecasts for all of 2019/20
SENTINEL_WINTERS = tuple(range(2017, 2024))


def winter_of(dates) -> pd.Series:
    d = pd.Series(pd.to_datetime(dates))
    return d.dt.year - (d.dt.month < 7).astype(int)


def months(winter: int) -> pd.DatetimeIndex:
    m = pd.date_range(f"{winter}-11-01", periods=MONTHS, freq="MS")
    if m[-1] >= pd.Timestamp("2025-01-01"):
        raise SystemExit("Nothing from 2025 or later is read.")
    return m


def load(name: str, gefs_dir: Path):
    from maloti import mountain

    def get(kind):
        return pd.read_csv(DATA / f"{name}_{kind}.csv.gz")
    sites = get("sites").drop(columns="relief_m")
    oro = pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()
    weather = pd.concat([mountain.season_features(gefs_dir / f"{name}_{w}.npz", sites, oro) for w in FORECAST_WINTERS], ignore_index=True)
    return (sites, weather, *(get(k) for k in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "sentinel2", "landsat")), winter_of)
