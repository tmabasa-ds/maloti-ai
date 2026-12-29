"""ECMWF's main forecast beside our own chances, as docs/ECMWF_INPUT_1_DESIGN.md says."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import mountain, practice, snowfall
from maloti.protocol import Protocol
from maloti.schemas import ContractError

KEY = snowfall.KEY
FEW = {"snowfall": ["ec_snow_log"], "cover": ["ec_snow_log", "ec_pack_log"]}
MORE = ["ec_temp_c", "ec_melt", "ec_past1_snow_log", "ec_past2_snow_log", "ec_past3_snow_log"]
FIRST, LAST_TAUGHT = 2016, 2020
STACKS = {t: {"recal": ["ours_odds"], "few": ["ours_odds", *f], "more": ["ours_odds", *f, *MORE]} for t, f in FEW.items()}


def inputs(target: str) -> list[str]:
    """What `inside` adds to our own model."""
    return FEW[target] + MORE


def odds(p) -> np.ndarray:
    p = np.clip(p, 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def features(f: dict, ground: np.ndarray, sites: pd.DataFrame) -> pd.DataFrame:
    """ECMWF's inputs per site and target day for one winter. Days without a run are left out; a past day without one takes the snow of the run itself."""
    d = aw.to_sites(f, ground, sites).rename(columns={"snow_log": "ec_snow_log", "pack_log": "ec_pack_log"}).drop(columns="snow_mm")
    w, height = mountain.bilinear(sites), sites.elevation_m.to_numpy()
    t = np.einsum("rmpij,sij->rmps", f["temp"] + mountain.LAPSE_K_PER_M * ground, w) - 273.15 - mountain.LAPSE_K_PER_M * height
    d["ec_temp_c"], d["ec_melt"] = t.mean(axis=(1, 2)).ravel(), (np.clip(t, 0, None) / 4).sum(2).mean(1).ravel()
    wide = d.pivot(index="date", columns="site_id", values="ec_snow_log")
    for k in (1, 2, 3):
        past = wide.shift(k).stack(future_stack=True).rename(f"ec_past{k}_snow_log").reset_index()
        d = d.merge(past, on=KEY, how="left", validate="1:1")
        d[f"ec_past{k}_snow_log"] = d[f"ec_past{k}_snow_log"].fillna(d.ec_snow_log)
    return d.dropna().reset_index(drop=True)


def guard(train: set, scored: set) -> None:
    if train & scored or max(scored | train) >= 2025:
        raise ContractError("A scored or sealed winter must not train")


def stack_cover(d: pd.DataFrame, columns: list[str], train: list[int], scored: list[int], proto: Protocol) -> pd.Series:
    """Chances of snow on the ground for `scored` winters, from a curve fitted on clear mornings of `train`. `d` has y (missing when cloudy)."""
    guard(set(train), set(scored))
    fit, at = d[d.winter.isin(train) & d.y.notna()], d[d.winter.isin(scored)]
    return pd.Series(practice.build("seasonal", proto).fit(fit[columns], fit.y.astype(int)).predict_proba(at[columns])[:, 1], index=at.index)


def stack_snowfall(d: pd.DataFrame, record: pd.DataFrame, columns: list[str], train: list[int], scored: list[int], proto: Protocol) -> pd.Series:
    guard(set(train), set(scored))
    at = np.flatnonzero(d.winter.isin(scored))
    return pd.Series(snowfall.chances(d, record[record.winter.isin(train)], columns, ("linear",), proto, at), index=d.index[at])


def in_use(ours: pd.DataFrame, new: pd.Series) -> np.ndarray:
    """The new chance, or our own on days without an ECMWF run. Both share an index."""
    return new.reindex(ours.index).fillna(ours.ours).to_numpy()
