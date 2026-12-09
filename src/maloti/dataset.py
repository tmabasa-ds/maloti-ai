"""Join observations, forecasts and terrain into one analysis table. Labels and eligibility are defined here and nowhere else."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.protocol import Protocol
from maloti.schemas import ContractError, validate_observations, validate_sites, validate_weather


def cycle_labels(run, cutoff_utc: str) -> pd.Series:
    """Assumed IFS cycle from the initialisation time: 49R1 hindcast archive before the documented switch, 50R1 after."""
    cut = pd.Timestamp(cutoff_utc)
    r = pd.to_datetime(pd.Series(run), utc=True)
    return pd.Series(np.where(r.isna(), None, np.where(r >= cut, "50R1", "49R1")), index=r.index, dtype=object)


def prepare(sites: pd.DataFrame, obs: pd.DataFrame, weather: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    sites = validate_sites(sites)
    obs = validate_observations(obs)
    w = validate_weather(weather, proto["forecast"]["model"])
    ep = proto["endpoint"]
    obs["snow_fraction"] = obs.snow_pixel_share / obs.valid_fraction.replace(0, np.nan)
    ok = obs.valid_fraction.ge(ep["valid_fraction_min"]) & obs.snow_fraction.notna()
    obs["y"] = np.where(ok, (obs.snow_fraction >= ep["snow_fraction_min"]).astype(int), np.nan)
    # Exact calendar lag, never a row shift. Diagnostic baseline only: availability at forecast issue is unverified.
    lag = obs[["site_id", "date", "y"]].copy()
    lag["date"] = lag.date + pd.Timedelta(days=2)
    lag = lag.rename(columns={"y": "lag2_snow"})
    d = (obs.merge(lag, on=["site_id", "date"], how="left", validate="1:1")
            .merge(w, on=["site_id", "date"], how="left", validate="1:1")
            .merge(sites, on="site_id", how="left", validate="m:1"))
    if d.elevation_m.isna().any():
        raise ContractError("Observation rows without site metadata")
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    d["season_sin"] = np.sin(angle)
    d["season_cos"] = np.cos(angle)
    d["year"] = d.date.dt.year
    weather_cols = proto.feature_group("weather")
    d["weather_missing"] = d[weather_cols].isna().any(axis=1)
    d["ifs_cycle"] = cycle_labels(d.run_utc, proto["forecast"]["cycle_50r1_first_run_utc"]).to_numpy()
    d["eligible"] = d.y.notna() & np.isfinite(d[proto.all_features]).all(axis=1)
    return d


def require_weather_coverage(d: pd.DataFrame, limit: float) -> float:
    """Observation rows without forecast data must not be dropped silently."""
    share = float(d.weather_missing.mean())
    if share > limit:
        raise ContractError(f"Weather missing for {share:.1%} of observation rows (limit {limit:.1%}); fix retrieval, no silent drop")
    return share
