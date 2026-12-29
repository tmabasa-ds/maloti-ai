"""Round 7, as written down in docs/ROUND_7_DESIGN.md before the exam images were read: the last days' weather one by one, and what
the latest clear readings say at sites of similar height. Nothing from the exam winters teaches or chooses anything."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti import practice, round3, round5, round6
from maloti.protocol import Protocol
from maloti.round4 import KEY
from maloti.schemas import ContractError

LAST_TAUGHT, EXAM = 2020, (2021, 2022, 2023, 2024)
WEATHER = ("snow_mm", "temp_mean_c", "melt_degree_days", "humidity", "wind_ms", "freezing_margin_m")
PAST = 3
ALIKE_KM, ALIKE_M = 60.0, 150.0
SITE_DAYS = [f"past{k}_site_{c}" for k in range(1, PAST + 1) for c in WEATHER]
GRID_DAYS = [f"past{k}_grid_{c}" for k in range(1, PAST + 1) for c in WEATHER]
ALIKE = ["alike_snow", "alike_amount", "alike_weight"]
BASE = round6.CANDIDATES["daily_wide"]
CANDIDATES = {"wide": BASE, "weather": BASE + SITE_DAYS, "alike": BASE + ALIKE, "weather_alike": BASE + SITE_DAYS + ALIKE}
RIVAL_BASE = {"satellite": round5.RIVALS[round5.SATELLITE_ONLY] + round6.DAILY, "no_terrain": round5.RIVALS[round5.NO_TERRAIN] + round6.DAILY}


def rivals(chosen: str) -> dict[str, list[str]]:
    """Rivals that see what the chosen model sees, bar the forecast or the terrain. Heights count as terrain, so `no_terrain` gets no `alike`."""
    alike = ALIKE if "alike" in chosen else []
    return {"satellite_wide": RIVAL_BASE["satellite"] + alike, "no_terrain_wide": RIVAL_BASE["no_terrain"] + (GRID_DAYS if "weather" in chosen else [])}


def build(name: str, proto: Protocol):
    return round6.Averaged({**proto["models"]["boosting"], **round6.WIDE}, round6.SEEDS)


def past_days(weather: pd.DataFrame) -> pd.DataFrame:
    """The forecasts for the three days before D, each from the run issued the day before it. Missing at the start of a winter."""
    parts = []
    for _, f in weather.groupby(weather.date.dt.year):
        ids, days = pd.Index(sorted(f.site_id.unique())), pd.date_range(f.date.min(), f.date.max())
        cols = {f"past{k}_{h}_{c}": round3._grid(f, f"{h}_{c}", days, ids).shift(k).to_numpy().ravel().astype("float32") for k in range(1, PAST + 1) for h in ("site", "grid") for c in WEATHER}
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), **cols}))
    return pd.concat(parts, ignore_index=True)


def alike(read: pd.DataFrame, sites: pd.DataFrame, lag: int, max_age: int) -> pd.DataFrame:
    """The latest clear readings at other sites, weighted by distance, by difference in height and by age."""
    ids, z = pd.Index(sites.site_id), sites.elevation_m.to_numpy()
    like = np.exp(-round3.distances(sites) / ALIKE_KM) * np.exp(-np.abs(z[:, None] - z[None, :]) / ALIKE_M) * ~np.eye(len(ids), dtype=bool)
    parts = []
    for _, g in read.groupby(read.date.dt.year):
        days = pd.date_range(g.date.min(), g.date.max())
        clear = g.y.notna()
        (snow, age), (amount, _) = (round3._last(round3._grid(g.assign(v=g[c].where(clear)), "v", days, ids), lag, max_age) for c in ("snow", "amount"))
        weight = np.where(np.isnan(age), 0, np.exp(-(np.nan_to_num(age) - lag) / round3.NEAR_DAYS))
        total = weight @ like
        safe = np.where(total > 1e-9, total, 1)
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), "alike_snow": ((np.nan_to_num(snow) * weight) @ like / safe).ravel(),
                                   "alike_amount": ((np.nan_to_num(amount) * weight) @ like / safe).ravel(), "alike_weight": total.ravel()}))
    return pd.concat(parts, ignore_index=True)


def with_more(d6: pd.DataFrame, read: pd.DataFrame, days: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    lag, max_age = proto.image_lag_days(proto.lead_days_primary), proto["persistence"]["max_age_days"]
    out = d6.merge(days, on=KEY, how="left", validate="1:1").merge(alike(read, sites, lag, max_age), on=KEY, how="left", validate="1:1")
    if len(out) != len(d6) or out[ALIKE].isna().any().any():
        raise ContractError("Missing round 7 inputs; no imputation")
    return out


def sit(d: pd.DataFrame, columns: list[str], models: list) -> np.ndarray:
    """Train on every winter before the exam and give chances for the exam winters, as the average of `models`."""
    train, exam = d[(d.winter < LAST_TAUGHT) & d.y.notna()], d[d.winter.isin(EXAM)]
    if train.winter.max() >= min(EXAM):
        raise ContractError("An exam winter must not train a model")
    return np.mean([m.fit(train[columns], train.y.astype(int)).predict_proba(exam[columns])[:, 1] for m in models], axis=0)


def published(proto: Protocol) -> list:
    return [practice.build(f"{round3.CHOSEN}_{k}", proto) for k in ("logistic", "trees")]
