"""Forecast features at a site, computed twice from the same GEFS members: once at the height of the forecast model's own ground
and once at the real height of the site. The two sets have the same columns, so comparing models built on them isolates what
knowing the terrain adds. The model's ground is a smoothed surface, often hundreds of metres below a Maloti ridge.

Steps, for each member and 6-hour period:
1. Move the 2 m temperature to the target height with a fixed lapse rate (6.5 K per km).
2. Work out the wet-bulb temperature, which decides whether falling water arrives as snow.
3. Split precipitation into snow and rain with a linear ramp between two wet-bulb temperatures.
4. Carry a simple snowpack from day to day: add snow, melt it by degree-days.
5. Keep two fading memories of recent snowfall (3 and 10 days). Shaded slopes hold patches long after a melt sum says bare.
Steps 4 and 5 only use runs issued up to the forecast day.

No constant here was fitted to Maloti labels. They are textbook values, fixed before any score was computed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.providers import gefs

LAPSE_K_PER_M = 0.0065
SNOW_ALL_BELOW_C, SNOW_NONE_ABOVE_C = 0.0, 2.0  # wet-bulb ramp
MELT_MM_PER_DEGREE_DAY = 4.0
MEMORY_DAYS = (3, 10)
HEAVY_SNOW_MM = 2.0  # water equivalent; about 2 cm of fresh snow

FEATURES = ["snow_mm", "snow_chance", "snow_spread_mm", "precip_mm", "temp_mean_c", "temp_min_c", "freezing_margin_m", "humidity", "wind_ms",
            "melt_degree_days", "pack_mm", "pack_log", "recent_3d_log", "recent_10d_log"]


def bilinear(sites: pd.DataFrame) -> np.ndarray:
    """Weights[site, lat, lon] onto the kept grid."""
    w = np.zeros((len(sites), len(gefs.LATS), len(gefs.LONS)))
    y = (gefs.LATS[0] - sites.latitude.to_numpy()) / 0.25
    x = (sites.longitude.to_numpy() - gefs.LONS[0]) / 0.25
    if y.min() < 0 or x.min() < 0 or y.max() > len(gefs.LATS) - 1 or x.max() > len(gefs.LONS) - 1:
        raise ValueError("Site outside the kept forecast grid")
    i, j = np.minimum(y.astype(int), len(gefs.LATS) - 2), np.minimum(x.astype(int), len(gefs.LONS) - 2)
    fy, fx, n = y - i, x - j, np.arange(len(sites))
    w[n, i, j], w[n, i + 1, j], w[n, i, j + 1], w[n, i + 1, j + 1] = (1 - fy) * (1 - fx), fy * (1 - fx), (1 - fy) * fx, fy * fx
    return w


def pressure_hpa(height_m):
    return 1013.25 * (1 - 2.25577e-5 * np.asarray(height_m)) ** 5.25588


def vapour_pressure_hpa(temp_c):
    return 6.112 * np.exp(17.625 * temp_c / (243.04 + temp_c))


def wet_bulb_c(temp_c, rh):
    """Stull (2011), from temperature and relative humidity in percent."""
    rh = np.clip(rh, 5, 99)
    return (temp_c * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(temp_c + rh) - np.arctan(rh - 1.676331)
            + 0.00391838 * rh**1.5 * np.arctan(0.023101 * rh) - 4.686035)


def snow_share(wet_bulb):
    return np.clip((SNOW_NONE_ABOVE_C - wet_bulb) / (SNOW_NONE_ABOVE_C - SNOW_ALL_BELOW_C), 0, 1)


def snowpack(snow_day, melt_day, snow_last, melt_last, snow_mid=(), melt_mid=()):
    """`snow_mid` and `melt_mid` hold one [run, site] array for each further whole day of the same run, for targets more than a day ahead.
    Water equivalent at 06 UTC on each target day. `snow_day` and `melt_day` [run, site] cover the 24 hours after each run;
    the `_last` pair covers the final 6 hours up to the target morning. Starts bare on 30 April."""
    pack, out = np.zeros(snow_day.shape[1]), np.empty_like(snow_day)
    for r in range(len(snow_day)):
        pack = np.maximum(pack + snow_day[r] - melt_day[r], 0)
        at = pack
        for s, m in zip(snow_mid, melt_mid, strict=True):
            at = np.maximum(at + s[r] - m[r], 0)
        out[r] = np.maximum(at + snow_last[r] - melt_last[r], 0)
    return out


def memory(snow_day, snow_last, days, snow_mid=()):
    """Snowfall so far, fading by a factor e every `days` days, up to 06 UTC on each target day."""
    keep, m, out = np.exp(-1 / days), np.zeros(snow_day.shape[1]), np.empty_like(snow_day)
    for r in range(len(snow_day)):
        m = m * keep + snow_day[r]
        at = m
        for s in snow_mid:
            at = at * keep + s[r]
        out[r] = at + snow_last[r]
    return out


def _at_height(site_vals: dict, height: np.ndarray, ground: np.ndarray, hum_kind: str, lead: int = 1) -> dict:
    """Features at `height` [site]. `site_vals` holds arrays [run, member, period, site] interpolated from the grid.
    With `lead` above 1 the weather of the target day is that many days into the run, and the snowpack and the memories pass through the
    same run's days in between."""
    shift = LAPSE_K_PER_M * (ground - height)
    t = site_vals["temp"] - 273.15 + shift
    tmin = site_vals["tmin"] - 273.15 + shift
    if hum_kind == "specific":
        e = site_vals["hum"] * pressure_hpa(ground) / (0.622 + 0.378 * site_vals["hum"])
    else:
        e = vapour_pressure_hpa(site_vals["hum"] - 273.15)
    e = e * pressure_hpa(height) / pressure_hpa(ground)  # same moisture per kilogram of air at the new height
    rh = np.clip(100 * e / vapour_pressure_hpa(t), 0, 100)
    snow = site_vals["precip"] * snow_share(wet_bulb_c(t, rh))
    melt = np.clip(t, 0, None) / 4  # degree-days in 6 hours
    first = 4 * (lead - 1)
    day_mean = lambda v, k: v[:, :, 4 * k:4 * k + 4].sum(2).mean(1)  # noqa: E731
    snow_mid, melt_mid = ([day_mean(v, k) for k in range(1, lead)] for v in (snow, melt))
    snow_day, melt_day = day_mean(snow, 0), day_mean(melt, 0)
    wind, water = site_vals["wind"][:, :, first:first + 5], site_vals["precip"][:, :, first:first + 5]
    t, tmin, rh, snow, melt = (v[:, :, first:first + 5] for v in (t, tmin, rh, snow, melt))
    total = snow.sum(axis=2)
    snow_last = snow[:, :, 4].mean(1)
    pack = snowpack(snow_day, MELT_MM_PER_DEGREE_DAY * melt_day, snow_last, MELT_MM_PER_DEGREE_DAY * melt[:, :, 4].mean(1),
                    snow_mid, [MELT_MM_PER_DEGREE_DAY * m for m in melt_mid])
    zero = np.zeros_like(snow_day)
    t_mean = t.mean(axis=(1, 2))
    return dict(snow_mm=total.mean(1), snow_chance=(total >= HEAVY_SNOW_MM).mean(1), snow_spread_mm=total.std(1),
                precip_mm=water.sum(2).mean(1), temp_mean_c=t_mean, temp_min_c=tmin.min(2).mean(1),
                freezing_margin_m=t.min(2).mean(1) / LAPSE_K_PER_M, humidity=rh.mean(axis=(1, 2)), wind_ms=wind.mean(axis=(1, 2)),
                melt_degree_days=melt.sum(2).mean(1), snow_24h_mm=snow_day, snow_last_6h_mm=snow_last, thaw_24h=melt_day, thaw_last_6h=melt[:, :, 4].mean(1),
                snow_mid_mm=sum(snow_mid, zero), thaw_mid=sum(melt_mid, zero), snow_mid_days=sum(((s >= HEAVY_SNOW_MM).astype(float) for s in snow_mid), zero),
                pack_mm=pack, pack_log=np.log1p(pack),
                **{f"recent_{k}d_log": np.log1p(memory(snow_day, snow_last, k, snow_mid)) for k in MEMORY_DAYS})


def season_features(path, sites: pd.DataFrame, orography: np.ndarray, lead: int = 1, far=None, beyond: bool = False) -> pd.DataFrame:
    """One row per site and target day, `lead` days after the run. `beyond` keeps the days past the
    morning after the last run. Beyond one day `far` names the file with the later hours of the same runs.
    Columns prefixed `grid_` use the forecast model's ground, `site_` the real height."""
    meta, data = gefs.load_season(path)
    incomplete = set(meta.get("incomplete_runs", []))
    if lead > 1:
        meta_far, later = gefs.load_season(far)
        if meta_far["runs"] != meta["runs"] or meta_far["hum_kind"] != meta["hum_kind"] or tuple(meta_far["steps"]) != gefs.FAR_STEPS:
            raise ValueError("The two files do not hold the same runs")
        incomplete |= set(meta_far.get("incomplete_runs", []))
        data = {k: np.concatenate([data[k], later[k]], axis=2) for k in data}
    w = bilinear(sites)
    ground = np.einsum("sij,ij->s", w, orography)
    # Interpolate temperature and dewpoint reduced to sea level, so a steep model slope between grid cells is not smeared into the site.
    sea = LAPSE_K_PER_M * orography
    vals = {}
    for k in ("precip", "temp", "tmin", "hum", "wind", "swe"):
        reduce_height = k in ("temp", "tmin")
        v = np.einsum("rmpij,sij->rmps", data[k] + (sea if reduce_height else 0), w)
        vals[k] = v - LAPSE_K_PER_M * ground if reduce_height else v
    runs = pd.to_datetime(meta["runs"])
    grid = _at_height(vals, ground, ground, meta["hum_kind"], lead)
    site = _at_height(vals, sites.elevation_m.to_numpy(), ground, meta["hum_kind"], lead)
    n = len(sites)
    out = {"site_id": np.tile(sites.site_id.to_numpy(), len(runs)), "date": np.repeat(runs + pd.Timedelta(days=lead), n), "source": meta["source"],
           "model_ground_m": np.tile(ground, len(runs)), "gefs_swe_mm": vals["swe"][:, :, lead].mean(1).ravel()}
    out |= {f"grid_{k}": v.ravel() for k, v in grid.items()} | {f"site_{k}": v.ravel() for k, v in site.items()}
    d = pd.DataFrame(out)
    gone = pd.to_datetime(sorted(incomplete)) + pd.Timedelta(days=lead)
    return d[~d.date.isin(gone) & (d.date <= runs[-1] + pd.Timedelta(days=lead if beyond else 1))].reset_index(drop=True)
