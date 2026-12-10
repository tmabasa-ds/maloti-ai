"""Join observations, forecasts and terrain into one analysis table. Labels and eligibility are defined here and nowhere else."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.protocol import Protocol
from maloti.schemas import ContractError, sensitivity_column, validate_observations, validate_sites, validate_weather


def cycle_labels(run, cutoff_utc: str) -> pd.Series:
    """Assumed IFS cycle from the initialisation time: 49R1 hindcast archive before the documented switch, 50R1 after."""
    cut = pd.Timestamp(cutoff_utc)
    r = pd.to_datetime(pd.Series(run), utc=True)
    return pd.Series(np.where(r.isna(), None, np.where(r >= cut, "50R1", "49R1")), index=r.index, dtype=object)


def label(obs: pd.DataFrame, share_col: str, ep: dict) -> np.ndarray:
    """1 or 0 on clear enough days, NaN otherwise. Cloud is masked, never called snow-free."""
    frac = obs[share_col] / obs.valid_fraction.replace(0, np.nan)
    ok = obs.valid_fraction.ge(ep["valid_fraction_min"]) & frac.notna()
    return np.where(ok, (frac >= ep["snow_fraction_min"]).astype(int), np.nan)


def persistence_features(obs: pd.DataFrame, lag_days: int, max_age_days: int) -> pd.DataFrame:
    """For each site and target day D: the newest clear label from day D-lag or earlier, at most `max_age_days` images back, and its age.
    Uses calendar days, never row positions. With no clear label in range, snow is 0 and the age is one day past the range."""
    out = []
    for sid, g in obs[["site_id", "date", "y"]].groupby("site_id"):
        days = pd.date_range(g.date.min(), g.date.max() + pd.Timedelta(days=lag_days))
        y = g.set_index("date").y.reindex(days)
        seen = pd.Series(np.where(y.notna(), days, pd.NaT), index=days, dtype="datetime64[ns]")
        last_y = y.ffill(limit=max_age_days - 1).shift(lag_days)
        last_seen = seen.ffill(limit=max_age_days - 1).shift(lag_days)
        age = (days - pd.DatetimeIndex(last_seen)).days.to_numpy(dtype=float)
        none = np.isnan(age)
        out.append(pd.DataFrame({"site_id": sid, "date": days, "persist_snow": np.where(none, 0.0, last_y.to_numpy()),
                                 "persist_age_days": np.where(none, lag_days + max_age_days, age)}))
    p = pd.concat(out, ignore_index=True)
    p["persist_snow_x_age"] = p.persist_snow * p.persist_age_days
    return p


def prepare(sites: pd.DataFrame, obs: pd.DataFrame, weather: pd.DataFrame, proto: Protocol, lead_days: int | None = None) -> pd.DataFrame:
    """One analysis table for one lead time (default: the primary lead)."""
    lead = proto.lead_days_primary if lead_days is None else int(lead_days)
    ep = proto["endpoint"]
    sites = validate_sites(sites)
    obs = validate_observations(obs, ep["ndsi_snow_min"])
    w = validate_weather(weather, proto["forecast"]["model"])
    w = w[w.lead_days == lead].drop(columns="lead_days")
    obs["snow_fraction"] = obs.snow_pixel_share / obs.valid_fraction.replace(0, np.nan)
    obs["y"] = label(obs, "snow_pixel_share", ep)
    for t in ep.get("ndsi_sensitivity", []):
        col = sensitivity_column(t)
        if col in obs.columns:
            obs[f"y_{col.removeprefix('snow_pixel_share_')}"] = label(obs, col, ep)
    # Exact calendar lag, never a row shift. Diagnostic baseline only: availability at forecast issue is unverified.
    lag = obs[["site_id", "date", "y"]].copy()
    lag["date"] = lag.date + pd.Timedelta(days=2)
    lag = lag.rename(columns={"y": "lag2_snow"})
    d = (obs.merge(lag, on=["site_id", "date"], how="left", validate="1:1")
            .merge(w, on=["site_id", "date"], how="left", validate="1:1")
            .merge(sites, on="site_id", how="left", validate="m:1"))
    per = proto["persistence"]
    d = d.merge(persistence_features(obs, proto.image_lag_days(lead), per["max_age_days"]), on=["site_id", "date"], how="left", validate="1:1")
    d["lead_days"] = lead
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
