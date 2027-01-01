"""ECMWF's forecast given the terrain and the same learning as our models, as docs/ECMWF_RIVAL_DESIGN.md says. No satellite input."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from maloti import ai_weather as aw
from maloti import mountain, practice, round7, snowfall
from maloti.protocol import Protocol
from maloti.schemas import ContractError

KEY = snowfall.KEY
PLAIN = ["snow_log", "precip_mm", "temp_mean_c", "temp_min_c", "freezing_margin_m", "melt_degree_days", "pack_log", "recent_3d_log", "recent_10d_log",
         *(f"past{k}_{c}" for k in (1, 2, 3) for c in ("snow_log", "temp_mean_c", "melt_degree_days"))]
SPREAD = ["snow_chance", "snow_spread_mm"]
TERRAIN = ["elevation_m", *practice.SHAPE, *practice.SEASON]


def columns(source: str) -> list[str]:
    return [*PLAIN, *(SPREAD if source == "ens" else []), *TERRAIN]


def features(f: dict, ground: np.ndarray, sites: pd.DataFrame, lead: int = 1) -> pd.DataFrame:
    """One winter's inputs per site and target day, at the site's real height. Days without a run are left out. With `lead` above 1, `f` must
    hold the later periods too, and the days before the target come from the same run as far back as it goes."""
    w, height = mountain.bilinear(sites), sites.elevation_m.to_numpy()
    at = lambda v: np.einsum("rmpij,sij->rmps", v, w)  # noqa: E731
    t = at(f["temp"] + mountain.LAPSE_K_PER_M * ground) - 273.15 - mountain.LAPSE_K_PER_M * height
    rain = at(f["precip"])
    snow, melt = rain * np.clip((aw.NONE_ABOVE_C - t) / aw.NONE_ABOVE_C, 0, 1), np.clip(t, 0, None) / 4
    gone, k, whole = np.isnan(rain).any(axis=(1, 2, 3)), mountain.MELT_MM_PER_DEGREE_DAY, (snow, melt)
    day, thaw = (np.nan_to_num(v[:, :, :4].sum(2).mean(1)) for v in whole)
    snow_mid, melt_mid = ([np.nan_to_num(v[:, :, 4 * j:4 * j + 4].sum(2).mean(1)) for j in range(1, lead)] for v in whole)
    earlier = {}  # what this run, or the ones before it, said of each of the three days before the target
    for back in (1, 2, 3):
        at_lead = max(lead - back, 1)
        s, tt, m = (v[:, :, 4 * (at_lead - 1):4 * at_lead + 1] for v in (snow, t, melt))
        was = {"snow_log": np.log1p(s.sum(2).mean(1)), "temp_mean_c": tt.mean(axis=(1, 2)), "melt_degree_days": m.sum(2).mean(1)}
        for c, v in was.items():
            shift = min(max(back - lead + 1, 0), len(v))  # with only two runs, three days back is before both
            earlier[back, c] = np.vstack([np.full_like(v[:shift], np.nan), v[:len(v) - shift]])
    rain, t, snow, melt = (v[:, :, 4 * (lead - 1):4 * lead + 1] for v in (rain, t, snow, melt))
    total = snow.sum(2)
    last, thaw_last = (np.nan_to_num(v[:, :, 4].mean(1)) for v in (snow, melt))
    out = {"snow_log": np.log1p(total.mean(1)), "precip_mm": rain.sum(2).mean(1), "temp_mean_c": t.mean(axis=(1, 2)), "temp_min_c": t.min(2).mean(1),
           "freezing_margin_m": t.min(2).mean(1) / mountain.LAPSE_K_PER_M, "melt_degree_days": melt.sum(2).mean(1),
           "pack_log": np.log1p(mountain.snowpack(day, k * thaw, last, k * thaw_last, snow_mid, [k * m for m in melt_mid])),
           "recent_3d_log": np.log1p(mountain.memory(day, last, 3, snow_mid)), "recent_10d_log": np.log1p(mountain.memory(day, last, 10, snow_mid)),
           "snow_chance": (total >= mountain.HEAVY_SNOW_MM).mean(1), "snow_spread_mm": total.std(1)}
    for back in (1, 2, 3):
        for c in ("snow_log", "temp_mean_c", "melt_degree_days"):
            past = earlier[back, c]
            out[f"past{back}_{c}"] = np.where(np.isnan(past), out[c], past)
    n = len(sites)
    d = pd.DataFrame({"site_id": np.tile(sites.site_id.to_numpy(), len(f["runs"])), "date": np.repeat(f["runs"] + pd.Timedelta(days=lead), n), **{c: v.ravel() for c, v in out.items()}})
    d = d[~np.repeat(gone, n)].merge(sites[["site_id", "elevation_m", *practice.SHAPE]], on="site_id", validate="m:1")
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    d["season_sin"], d["season_cos"], d["winter"] = np.sin(angle), np.cos(angle), d.date.dt.year
    if d.isna().any().any():
        raise ContractError("Missing ECMWF inputs; no imputation")
    return d


def folds(source_winters: list[int], plan: str) -> list[tuple[list[int], list[int]]]:
    """(winters to learn from, winters scored). `past` stops before the exam; `most` leaves out only the winter scored."""
    exam = [w for w in source_winters if w in round7.EXAM]
    if plan == "past":
        return [([w for w in source_winters if w < round7.LAST_TAUGHT], exam)]
    return [([w for w in source_winters if w != e], [e]) for e in exam]


def cover(d: pd.DataFrame, cols: list[str], plan: list, proto: Protocol) -> pd.DataFrame:
    """Chances of snow on the ground for the exam winters: our model's trees, and their average with a logistic curve. `d` has y."""
    parts = []
    for train, scored in plan:
        if set(train) & set(scored) or max(train + scored) >= 2025:
            raise ContractError("A scored or sealed winter must not train")
        fit, at = d[d.winter.isin(train) & d.y.notna()], d[d.winter.isin(scored)]
        y = fit.y.astype(int)
        trees = round7.build("alike", proto).fit(fit[cols], y).predict_proba(at[cols])[:, 1]
        line = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=proto["models"]["logistic"]["C"])).fit(fit[cols], y).predict_proba(at[cols])[:, 1]
        parts.append(at[KEY].assign(trees=trees, blend=(trees + line) / 2))
    return pd.concat(parts, ignore_index=True)


def fresh(d: pd.DataFrame, record: pd.DataFrame, cols: list[str], plan: list, proto: Protocol) -> pd.DataFrame:
    """Daily snowfall chances for the exam winters, by the recipe of Snowfall 1."""
    parts = []
    for train, scored in plan:
        if set(train) & set(scored) or max(train + scored) >= 2025:
            raise ContractError("A scored or sealed winter must not train")
        at, w = np.flatnonzero(d.winter.isin(scored)), record[record.winter.isin(train)]
        line, trees = (snowfall.chances(d, w, cols, (h,), proto, at) for h in ("linear", "trees"))
        parts.append(d.iloc[at][KEY].assign(trees=trees, blend=(trees + line) / 2))
    return pd.concat(parts, ignore_index=True)
