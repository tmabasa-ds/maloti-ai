"""Input contracts. Every input file is validated on load, and a violation stops the run."""
from __future__ import annotations

import numpy as np
import pandas as pd


class ContractError(ValueError):
    pass


SITE_COLUMNS = ["site_id", "latitude", "longitude", "elevation_m", "slope_deg", "aspect_sin", "aspect_cos"]
OBS_COLUMNS = ["site_id", "date", "valid_fraction", "snow_pixel_share"]
WEATHER_COLUMNS = ["site_id", "date", "model", "run_utc", "snowfall_cm", "depth_end_m", "depth_start_m", "temp_min_c", "temp_mean_c",
                   "positive_degree_hours", "precip_mm", "humidity_mean", "wind_mean"]


def _need(df: pd.DataFrame, cols: list[str], name: str) -> None:
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ContractError(f"{name} is missing columns {missing}")


def validate_sites(sites: pd.DataFrame) -> pd.DataFrame:
    _need(sites, SITE_COLUMNS, "sites")
    s = sites.sort_values("site_id").reset_index(drop=True)
    if not s.site_id.is_unique or s[SITE_COLUMNS].isna().any().any():
        raise ContractError("Missing or duplicate site metadata")
    if not s.latitude.between(-90, 90).all() or not s.longitude.between(-180, 180).all():
        raise ContractError("Site coordinates out of range")
    return s


def sensitivity_column(threshold: float) -> str:
    """Name of the extra observation column holding the snow share at an alternative NDSI threshold, e.g. snow_pixel_share_ndsi10."""
    return f"snow_pixel_share_ndsi{round(threshold * 100):02d}"


def validate_observations(obs: pd.DataFrame, ndsi_snow_min: float | None = None) -> pd.DataFrame:
    """With `ndsi_snow_min`, the file must say which NDSI threshold made its snow column, and it must be the protocol's."""
    _need(obs, OBS_COLUMNS, "observations")
    o = obs.copy()
    if ndsi_snow_min is not None:
        if "ndsi_threshold" not in o.columns:
            raise ContractError("observations have no ndsi_threshold column, so the snow label cannot be checked against the protocol; re-export them")
        if not np.isclose(o.ndsi_threshold.astype(float), ndsi_snow_min).all():
            raise ContractError(f"observations were made with NDSI threshold {sorted(o.ndsi_threshold.unique())}, the protocol says {ndsi_snow_min}")
    o["date"] = pd.to_datetime(o.date, errors="raise").dt.normalize()
    if o.duplicated(["site_id", "date"]).any():
        raise ContractError("Duplicate site/date")
    if not o.valid_fraction.dropna().between(0, 1).all() or not o.snow_pixel_share.dropna().between(0, 1).all():
        raise ContractError("Invalid observation fraction")
    for col in [c for c in o.columns if c.startswith("snow_pixel_share")]:
        if not o[col].dropna().between(0, 1).all() or (o[col] > o.valid_fraction + 1e-8).any():
            raise ContractError(f"Snow exceeds valid pixels in {col}")
    return o


def validate_weather(weather: pd.DataFrame, expected_model: str) -> pd.DataFrame:
    _need(weather, WEATHER_COLUMNS, "weather")
    w = weather.copy()
    w["date"] = pd.to_datetime(w.date, errors="raise").dt.normalize()
    # Files written before lead times existed hold only next-day forecasts.
    w["lead_days"] = w["lead_days"].astype(int) if "lead_days" in w.columns else 1
    if (w.lead_days < 1).any():
        raise ContractError("Lead days must be at least 1")
    if w.duplicated(["site_id", "date", "lead_days"]).any():
        raise ContractError("Duplicate site/date")
    if not w.model.eq(expected_model).all():
        raise ContractError("Unexpected forecast model")
    run = pd.to_datetime(w.run_utc, utc=True).dt.tz_localize(None)
    if not run.eq(w.date - pd.to_timedelta(w.lead_days, unit="D")).all():
        raise ContractError("Forecast issue time mismatch")
    for col in ("snowfall_cm", "depth_end_m", "depth_start_m", "precip_mm", "wind_mean", "positive_degree_hours"):
        if (w[col].dropna() < 0).any():
            raise ContractError(f"Negative values in {col}")
    if not w.humidity_mean.dropna().between(0, 100).all():
        raise ContractError("Humidity outside 0 to 100")
    if not w.temp_mean_c.dropna().between(-60, 60).all() or not w.temp_min_c.dropna().between(-60, 60).all():
        raise ContractError("Temperature outside plausible range")
    return w
