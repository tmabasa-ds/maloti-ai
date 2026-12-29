"""The chance that fresh snow falls, as written down in docs/SNOWFALL_1_DESIGN.md before any model was fitted.

The record says what changed between two clear looks, not on which day. Daily chances are therefore trained and scored through
windows: chance of a window = 1 - product of (1 - chance) over its days.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from maloti import practice, round7
from maloti.protocol import Protocol
from maloti.schemas import ContractError

BARE_MAX, RISE_MIN, MAX_DAYS, SENTINEL_MAX_DAYS, EM_ROUNDS = 0.05, 0.10, 7, 10, 5
KEY = ["site_id", "date"]
SEASON, SHAPE = practice.SEASON, practice.SHAPE
AT_SITE, AT_GRID = practice.SITE + SEASON + SHAPE, practice.GRID + SEASON
CANDIDATES = {"linear": AT_SITE, "trees": AT_SITE, "blend": AT_SITE, "blend_days": AT_SITE + round7.SITE_DAYS}
RIVALS = {"season": SEASON + ["elevation_m"], "noaa": ["grid_snow_log", "grid_snow_chance"], "height_only": ["site_snow_log", "site_snow_chance"]}


def no_terrain(chosen: str) -> list[str]:
    return AT_GRID + (round7.GRID_DAYS if chosen == "blend_days" else [])


def kind(name: str, chosen: str) -> tuple[str, ...]:
    if name in RIVALS or name == "linear":
        return ("linear",)
    if name == "no_terrain":
        return kind(chosen, chosen)
    return ("trees",) if name == "trees" else ("linear", "trees")


def daily(weather: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """Every input for every site-day that has a forecast. Nothing here comes from a satellite."""
    d = weather.merge(sites, on="site_id", validate="m:1").merge(round7.past_days(weather), on=KEY, how="left", validate="1:1")
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    d["season_sin"], d["season_cos"] = np.sin(angle), np.cos(angle)
    d["grid_snow_log"], d["site_snow_log"], d["gefs_swe_log"] = np.log1p(d.grid_snow_mm), np.log1p(d.site_snow_mm), np.log1p(d.gefs_swe_mm)
    d["winter"] = d.date.dt.year
    past = round7.SITE_DAYS + round7.GRID_DAYS  # missing on the first days of a winter: take the forecast for D itself
    for c in past:
        d[c] = d[c].fillna(d[c.split("_", 1)[1]])
    need = sorted({*AT_SITE, *AT_GRID, *past, "elevation_m"})
    if d[need].isna().any().any():
        raise ContractError("Missing snowfall inputs; no imputation")
    return d[[*KEY, "winter", *need]].sort_values(KEY, ignore_index=True)


def windows(looks: pd.DataFrame, max_days: int, start: tuple[float, float] = (0, BARE_MAX), rise: float = RISE_MIN) -> pd.DataFrame:
    """One row per pair of neighbouring clear looks in a winter. `looks` has clear looks only: site_id, date, amount (0 to 1), snow (bool).
    `start` is the covered share at the opening look, from (included) to (not included). `fell` is 1 if fresh snow lay at the closing look."""
    c = looks.sort_values(KEY).assign(winter=lambda x: x.date.dt.year)
    g = c.groupby(["site_id", "winter"])
    c = c.assign(opened=g.date.shift(1), before=g.amount.shift(1), was_snow=g.snow.shift(1)).dropna(subset=["opened"])
    c["days"] = (c.date - c.opened).dt.days
    bare = start[0] == 0
    keep = (c.days <= max_days) & (c.before >= start[0]) & (c.before < start[1]) & (c.was_snow.astype(bool) != bare)
    c = c[keep]
    return c.assign(fell=(c.snow.astype(bool) & (c.amount - c.before >= rise)).astype(int)).rename(columns={"date": "closed"})[
        ["site_id", "winter", "opened", "closed", "days", "before", "amount", "fell"]].reset_index(drop=True)


def looks_read(read: pd.DataFrame) -> pd.DataFrame:
    r = read[read.y.notna()]
    return r[[*KEY, "amount"]].assign(snow=r.y == 1)


def looks_sentinel(sentinel: pd.DataFrame) -> pd.DataFrame:
    s = sentinel[sentinel.valid_fraction >= 0.7]
    return pd.DataFrame({"site_id": s.site_id, "date": pd.to_datetime(s.date), "amount": s.snow_share, "snow": s.snow_share >= BARE_MAX})


def days_of(w: pd.DataFrame, d: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """(windows whose every day has a forecast, row in `d` of each of their days, window number of each of those days)."""
    n = w.days.to_numpy()
    which = np.repeat(np.arange(len(w)), n)
    step = np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n) + 1
    day = w.opened.to_numpy()[which] + step.astype("timedelta64[D]")
    row = pd.MultiIndex.from_frame(d[KEY]).get_indexer(pd.MultiIndex.from_arrays([w.site_id.to_numpy()[which], day]))
    whole = np.bincount(which, row < 0, len(w)) == 0
    use = whole[which]
    return w[whole].reset_index(drop=True), row[use], (np.cumsum(whole) - 1)[which[use]]


def join(p_day: np.ndarray, which: np.ndarray, n: int) -> np.ndarray:
    return 1 - np.exp(np.bincount(which, np.log1p(-np.clip(p_day, 0, 1 - 1e-9)), n))


def _model(how: str, proto: Protocol):
    lg = proto["models"]["logistic"]
    if how == "linear":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=lg["max_iter"] * 3, C=lg["C"]))
    return HistGradientBoostingClassifier(**proto["models"]["boosting"], early_stopping=False)


def fit(x: np.ndarray, which: np.ndarray, fell: np.ndarray, how: str, proto: Protocol, rounds: int = EM_ROUNDS):
    """Daily chances from windows. A snowfall is shared among the days of its window, in equal parts at first."""
    in_snow = fell[which] == 1
    share = np.where(in_snow, 1 / np.bincount(which)[which], 0.0)
    rows, y = np.concatenate([np.arange(len(x)), np.flatnonzero(in_snow)]), np.concatenate([np.zeros(len(x)), np.ones(in_snow.sum())])
    m = None
    for _ in range(rounds):
        weight = np.concatenate([1 - share, share[in_snow]])
        use = weight > 1e-6
        m = _model(how, proto)
        step = m.steps[-1][0] + "__sample_weight" if how == "linear" else "sample_weight"
        m.fit(x[rows[use]], y[use], **{step: weight[use]})
        p = m.predict_proba(x)[:, 1]
        share = np.where(in_snow, np.minimum(p / np.maximum(join(p, which, len(fell))[which], 1e-12), 1), 0.0)
    return m


def chances(d: pd.DataFrame, train: pd.DataFrame, columns: list[str], hows: tuple[str, ...], proto: Protocol, at: np.ndarray) -> np.ndarray:
    """Daily chances at rows `at` of `d`, from models trained on the windows `train`."""
    w, row, which = days_of(train, d)
    x = d[columns].to_numpy("float32")
    if set(d.winter.to_numpy()[row]) & set(d.winter.to_numpy()[at]):
        raise ContractError("A scored winter must not train a model")
    return np.mean([fit(x[row], which, w.fell.to_numpy(), h, proto).predict_proba(x[at])[:, 1] for h in hows], axis=0)


def score_windows(w: pd.DataFrame, d: pd.DataFrame, p_days: pd.DataFrame) -> pd.DataFrame:
    """Window chances from daily chances. `p_days` shares the index of `d`, one column per model; days not scored are nan."""
    kept, row, which = days_of(w, d)
    out = kept.assign(y=kept.fell, date=kept.closed, **{m: join(p_days[m].to_numpy()[row], which, len(kept)) for m in p_days})
    return out.dropna(subset=list(p_days)).reset_index(drop=True)


def gain(p: pd.DataFrame, model: str, against: str, draws: int, seed: int) -> dict:
    """Error removed, with intervals from resampling whole winters and calendar weeks."""
    by_winter = practice.compare(p, model, against, draws, seed)
    weeks = p.assign(winter=p.winter * 100 + p.date.dt.day_of_year // 7)
    by_week = practice.compare(weeks, model, against, draws, seed)["skill_95pct"]
    return {**by_winter, "skill_95pct_weeks": by_week, "clear": bool(by_winter["skill_95pct"][0] > 0 and by_week[0] > 0)}
