"""Synthetic data for plumbing tests only. Terrain is built into the truth and cloud is independent of storms,
so nothing computed from these data says anything about the Maloti-Drakensberg."""
from __future__ import annotations

import numpy as np
import pandas as pd


def synthetic_data():
    rng = np.random.default_rng(42)
    s = pd.DataFrame({"site_id": [f"S{i:02}" for i in range(12)], "latitude": np.linspace(-28.8, -30, 12), "longitude": np.linspace(28.4, 29.3, 12),
                      "elevation_m": np.linspace(1700, 3200, 12), "slope_deg": rng.uniform(2, 35, 12), "aspect_sin": rng.uniform(-1, 1, 12),
                      "aspect_cos": rng.uniform(-1, 1, 12)})
    rows, obs = [], []
    for year in [2024, 2025, 2026]:
        for date in pd.date_range(f"{year}-05-01", f"{year}-09-30"):
            storm = rng.normal()
            cold = rng.normal(2, 3)
            for a in s.itertuples():
                t = cold - (a.elevation_m - 2400) / 500 + rng.normal()
                snow = max(0, storm * 3 - t + rng.normal())
                depth = max(0, snow / 100 + rng.normal(0, .02))
                p = 1 / (1 + np.exp(-(-3 + .5 * snow - .22 * t + .0008 * (a.elevation_m - 2400) - .5 * a.aspect_cos)))
                event = rng.random() < p
                clear = rng.uniform(.45, 1)
                frac = rng.uniform(.06, .6) if event else rng.uniform(0, .02)
                obs.append(dict(site_id=a.site_id, date=date, valid_fraction=clear, snow_pixel_share=frac * clear))
                rows.append(dict(site_id=a.site_id, date=date, model="ecmwf_ifs", run_utc=date - pd.Timedelta(days=1), snowfall_cm=snow, depth_end_m=depth,
                                 depth_start_m=depth / 2, temp_min_c=t - 3, temp_mean_c=t, positive_degree_hours=max(t, 0) * 30,
                                 precip_mm=max(0, storm * 3 + 4), humidity_mean=65 + storm * 5, wind_mean=10 + abs(storm) * 4))
    return s, pd.DataFrame(obs), pd.DataFrame(rows)


def make_world(n_sites: int = 20, seed: int = 1, terrain_effect: float = 0.0, site_effect_sd: float = 0.0):
    """Parameterised synthetic world for design checks. `terrain_effect` scales a direct elevation and aspect effect on snow presence;
    `site_effect_sd` adds random per-site offsets unrelated to any terrain column. Cloud is independent of snow."""
    rng = np.random.default_rng(seed)
    s = pd.DataFrame({"site_id": [f"S{i:02}" for i in range(n_sites)], "latitude": np.linspace(-28.8, -30, n_sites), "longitude": np.linspace(28.4, 29.3, n_sites),
                      "elevation_m": rng.uniform(1700, 3200, n_sites), "slope_deg": rng.uniform(2, 35, n_sites), "aspect_sin": rng.uniform(-1, 1, n_sites),
                      "aspect_cos": rng.uniform(-1, 1, n_sites)})
    off = rng.normal(0, site_effect_sd, n_sites) if site_effect_sd else np.zeros(n_sites)
    rows, obs = [], []
    for year in [2024, 2025, 2026]:
        for date in pd.date_range(f"{year}-05-01", f"{year}-09-30"):
            storm, cold = rng.normal(), rng.normal(2, 3)
            for i, a in enumerate(s.itertuples()):
                t = cold - 1 + rng.normal()
                snow = max(0, storm * 3 - t + rng.normal())
                depth = max(0, snow / 100 + rng.normal(0, .02))
                logit = -3 + .5 * snow - .22 * t + terrain_effect * (.0008 * (a.elevation_m - 2400) - .5 * a.aspect_cos) + off[i]
                event = rng.random() < 1 / (1 + np.exp(-logit))
                clear = rng.uniform(.45, 1)
                frac = rng.uniform(.06, .6) if event else rng.uniform(0, .02)
                obs.append(dict(site_id=a.site_id, date=date, valid_fraction=clear, snow_pixel_share=frac * clear))
                rows.append(dict(site_id=a.site_id, date=date, model="ecmwf_ifs", run_utc=date - pd.Timedelta(days=1), snowfall_cm=snow, depth_end_m=depth,
                                 depth_start_m=depth / 2, temp_min_c=t - 3, temp_mean_c=t, positive_degree_hours=max(t, 0) * 30,
                                 precip_mm=max(0, storm * 3 + 4), humidity_mean=65 + storm * 5, wind_mean=10 + abs(storm) * 4))
    return s, pd.DataFrame(obs), pd.DataFrame(rows)
