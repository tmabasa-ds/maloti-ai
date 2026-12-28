"""Scores on the development winters: forecasts from GEFSv12, snow labels from MODIS, every prediction made for a winter the model
never saw. Sealed test winters are refused on load.

Two rounds were run, both on development winters only. Round 1 asked whether terrain helps a forecast that knows nothing of the
snow already lying there. Round 2 added the last satellite look, after round 1 showed it to be the strongest single input.
Because the round 2 design was chosen on these winters, only the sealed winters can confirm it.

Round 1, simplest first:
- seasonal: time of year only.
- raw_forecast: the forecast's own snowfall and snow on the ground, calibrated.
- weather_only: every forecast feature, at the height of the forecast model's own ground.
- terrain_fixed: weather_only plus height, slope and aspect as fixed additions (the design of protocol 1.x).
- mountain: the same forecast features worked out at the site's real height, plus slope and aspect.
- mountain_trees: the same inputs in boosted trees.
- persistence: the newest clear satellite look available before the forecast run, its age, and time of year.
- weather_site_habit: weather_only plus a free base rate per site. A control that shows how much is site habit.

Round 2, each an equal average of a logistic model and boosted trees:
- satellite: the last clear look (snowy or not, share of ground covered, age), how much of the region was snowy in its last looks,
  and time of year. No forecast. The rival to beat.
- satellite_weather: satellite plus the forecast at the height of the forecast model's own ground.
- maloti: satellite plus the forecast worked out at the site's real height, plus slope and aspect. The candidate.
"""
from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from maloti.dataset import label, persistence_features
from maloti.evaluation import evaluate, km_between
from maloti.mountain import FEATURES
from maloti.protocol import Protocol
from maloti.schemas import ContractError, validate_observations

SEASON = ["season_sin", "season_cos"]
SHAPE = ["slope_deg", "aspect_sin", "aspect_cos"]
PERSIST = ["persist_snow", "persist_age_days", "persist_snow_x_age"]
LOOK = PERSIST + ["look_share", "look_share_log", "look_share_x_age", "region_snowy"]
GRID = [f"grid_{f}" for f in FEATURES] + ["grid_snow_log", "gefs_swe_log"]
SITE = [f"site_{f}" for f in FEATURES] + ["site_snow_log", "gefs_swe_log"]
MODELS: dict[str, list[str]] = {
    "seasonal": SEASON,
    "raw_forecast": ["grid_snow_log", "gefs_swe_log"],
    "weather_only": GRID + SEASON,
    "terrain_fixed": GRID + SEASON + ["elevation_m"] + SHAPE,
    "mountain": SITE + SEASON + SHAPE,
    "mountain_trees": SITE + SEASON + SHAPE,
    "persistence": PERSIST + SEASON,
    "weather_site_habit": GRID + SEASON + ["site_id"],
}
ROUND_2 = {"satellite": LOOK + SEASON, "satellite_weather": LOOK + GRID + SEASON, "maloti": LOOK + SITE + SEASON + SHAPE}
for _name, _cols in ROUND_2.items():
    MODELS[f"{_name}_logistic"] = MODELS[f"{_name}_trees"] = _cols
CANDIDATE, RIVAL, NO_TERRAIN = "maloti", "satellite", "satellite_weather"


def build(name: str, proto: Protocol):
    lg, bo = proto["models"]["logistic"], proto["models"]["boosting"]
    logistic = LogisticRegression(max_iter=lg["max_iter"] * 3, C=lg["C"])
    if name.endswith("_trees"):
        return HistGradientBoostingClassifier(**bo, early_stopping=False)
    if name == "weather_site_habit":
        num = [c for c in MODELS[name] if c != "site_id"]
        return make_pipeline(ColumnTransformer([("num", StandardScaler(), num), ("site", OneHotEncoder(handle_unknown="ignore"), ["site_id"])]), logistic)
    return make_pipeline(StandardScaler(), logistic)


def looks(obs: pd.DataFrame, lag_days: int, max_age_days: int) -> pd.DataFrame:
    """The last clear look at each site before the forecast run, for one winter. `obs` needs `y` and `share` (snow share of clear ground).
    `region_snowy` is the share of sites whose own last look showed snow, over sites with a look in range."""
    p = persistence_features(obs, lag_days, max_age_days)
    days = pd.date_range(obs.date.min(), obs.date.max() + pd.Timedelta(days=lag_days))
    share = obs.assign(share=obs.share.where(obs.y.notna())).pivot(index="date", columns="site_id", values="share").reindex(days)
    last = share.ffill(limit=max_age_days - 1).shift(lag_days).rename_axis("date").reset_index().melt("date", var_name="site_id", value_name="look_share")
    p = p.merge(last, on=["site_id", "date"], how="left", validate="1:1")
    seen = p.look_share.notna()
    region = p.persist_snow.where(seen).groupby(p.date).mean()
    p["region_snowy"] = p.date.map(region).fillna(0)
    p["look_share"] = p.look_share.fillna(0)
    p["look_share_log"] = np.log(p.look_share + 0.01)
    p["look_share_x_age"] = p.look_share * p.persist_age_days
    return p


def table(sites: pd.DataFrame, obs: pd.DataFrame, features: pd.DataFrame, proto: Protocol, share: str = "snow_pixel_share",
          keep_unseen: bool = False) -> pd.DataFrame:
    """One row per clear site-day in a development winter that also has a forecast. `keep_unseen` keeps cloudy days too, with y missing."""
    ep = proto["endpoint"]
    obs = validate_observations(obs, ep["ndsi_snow_min"])
    sealed = {s.test_year for s in proto.stages}
    if obs.date.dt.year.isin(sealed).any() or obs.date.dt.year.max() >= min(sealed) or features.date.dt.year.max() >= min(sealed):
        raise ContractError("Sealed test winters must not be in the development data")
    obs["y"] = label(obs, share, ep)
    obs["share"] = obs[share] / obs.valid_fraction.where(obs.valid_fraction > 0)
    lag = proto.image_lag_days(proto.lead_days_primary)
    parts = [looks(g, lag, proto["persistence"]["max_age_days"]) for _, g in obs.groupby(obs.date.dt.year)]
    d = (obs[["site_id", "date", "y", "valid_fraction"]].merge(features, on=["site_id", "date"], validate="1:1")
         .merge(pd.concat(parts, ignore_index=True), on=["site_id", "date"], how="left", validate="1:1")
         .merge(sites, on="site_id", validate="m:1"))
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    d["season_sin"], d["season_cos"] = np.sin(angle), np.cos(angle)
    d["grid_snow_log"], d["site_snow_log"], d["gefs_swe_log"] = np.log1p(d.grid_snow_mm), np.log1p(d.site_snow_mm), np.log1p(d.gefs_swe_mm)
    d["winter"] = d.date.dt.year
    if not keep_unseen:
        d = d[d.y.notna()].copy()
        d["y"] = d.y.astype(int)
    if d[sorted({c for cols in MODELS.values() for c in cols})].isna().any().any():
        raise ContractError("Missing feature values; no imputation")
    return d.sort_values(["date", "site_id"]).reset_index(drop=True)


def regions(sites: pd.DataFrame, k: int = 5) -> pd.Series:
    """Split the sites into k compact groups of similar size by position along the range, north-east to south-west."""
    along = sites.latitude + sites.longitude
    return pd.Series(pd.qcut(along.rank(method="first"), k, labels=False).to_numpy(), index=sites.site_id)


_shared: dict = {}


def _share(d, names, proto, columns):
    """Give each worker one copy of the table, so that a job only carries row numbers."""
    _shared["all"] = (d, names, proto, columns)


def _fold(rows):
    d, names, proto, columns = _shared["all"]
    d_train, d_test = d.iloc[rows[0]], d.iloc[rows[1]]
    out = {}
    for name in names:
        m = build(name, proto)
        m.fit(d_train[columns[name]], d_train.y.astype(int))
        out[name] = m.predict_proba(d_test[columns[name]])[:, 1]
    return d_test.index, out


def predict(d: pd.DataFrame, proto: Protocol, names: Iterable[str] = tuple(MODELS), region: pd.Series | None = None, buffer_km: float = 15,
            only_past: bool = False, min_past: int = 8, workers: int = 4, blends: dict[str, list[str]] | None = None) -> pd.DataFrame:
    """Out-of-sample predictions. Each winter is held out in turn. With `region`, that winter's scores for a group of sites come
    from a model that also never saw those sites or any within `buffer_km`. With `only_past`, only earlier winters train the model.
    `blends` adds models to those of round 2: a name and its inputs, each scored as the average of a logistic model and boosted trees."""
    blends = blends or {}
    columns = MODELS | {f"{n}_{k}": c for n, c in blends.items() for k in ("logistic", "trees")}
    names = [n for n in names if not (region is not None and n == "weather_site_habit")]
    where = d.drop_duplicates("site_id").set_index("site_id")
    jobs = []
    known = d.y.notna()

    def add(train, test):
        if test.any():
            jobs.append((np.flatnonzero(train & known), np.flatnonzero(test)))

    for w in sorted(d.winter.unique()):
        past = d.winter < w if only_past else d.winter != w
        if only_past and d.winter[past].nunique() < min_past:
            continue
        if region is None:
            add(past, d.winter == w)
            continue
        for r in sorted(region.unique()):
            held = region.index[region == r]
            near = {s for s in where.index if min(km_between(where.latitude[s], where.longitude[s], where.latitude[h], where.longitude[h]) for h in held
                                                  if h in where.index) <= buffer_km}
            add(past & ~d.site_id.isin(near), (d.winter == w) & d.site_id.isin(held))
    parts = []
    slim = d[sorted({"y", *(c for n in names for c in columns[n])})]
    with ProcessPoolExecutor(workers, initializer=_share, initargs=(slim, names, proto, columns)) as ex:
        for idx, got in ex.map(_fold, jobs):
            parts.append(pd.DataFrame(got, index=idx))
    p = pd.concat(parts).sort_index()
    for name in [*ROUND_2, *blends]:
        if f"{name}_logistic" in p and f"{name}_trees" in p:
            p[name] = (p.pop(f"{name}_logistic") + p.pop(f"{name}_trees")) / 2
    return d.loc[p.index, ["site_id", "date", "winter", "y", "elevation_m"]].join(p)


def _losses(p: pd.DataFrame, names: list[str]) -> np.ndarray:
    """[winter, 1 + models]: row count, then summed squared error for each model."""
    sq = pd.DataFrame({n: (p[n] - p.y) ** 2 for n in names}).groupby(p.winter).sum()
    return np.column_stack([p.groupby("winter").size(), sq.to_numpy()])


def compare(p: pd.DataFrame, model: str, against: str, draws: int, seed: int) -> dict:
    """Share of the `against` model's Brier error that `model` removes, with an interval from resampling whole winters."""
    t = _losses(p, [against, model])
    pick = np.random.default_rng(seed).integers(len(t), size=(draws, len(t)))
    s = t[pick].sum(axis=1)
    skill = 1 - s[:, 2] / s[:, 1]
    return {"model": model, "against": against, "skill": float(1 - t[:, 2].sum() / t[:, 1].sum()), "skill_95pct": [float(v) for v in np.quantile(skill, [0.025, 0.975])],
            "winters_better": int((t[:, 2] < t[:, 1]).sum()), "winters": int(len(t))}


def scores(p: pd.DataFrame, names: Iterable[str]) -> dict:
    return {n: evaluate(p.y, p[n]) for n in names if n in p}


def reliability(p: pd.DataFrame, name: str, edges=(0, .01, .02, .05, .1, .2, .3, .5, .7, 1.0000001)) -> list[dict]:
    g = p.groupby(pd.cut(p[name], edges, right=False), observed=True)
    return [{"from": float(k.left), "to": float(min(k.right, 1)), "n": int(len(v)), "forecast": float(v[name].mean()), "observed": float(v.y.mean())} for k, v in g]


def spells(p: pd.DataFrame, gap_days: int = 3) -> pd.Series:
    """Number of separate snow spells per winter: event dates more than `gap_days` apart start a new one."""
    ev = p[p.y == 1].drop_duplicates("date").sort_values("date")
    new = ev.groupby("winter").date.diff().dt.days.fillna(999) > gap_days
    return new.groupby(ev.winter).sum().reindex(sorted(p.winter.unique()), fill_value=0).astype(int)


def power(p: pd.DataFrame, model: str, against: str, test_winters: Iterable[int], draws: int, seed: int, worlds: int = 400, block_days: int = 7) -> list[dict]:
    """How often a sealed test on K winters would give a clear answer, if the future looks like the development winters.
    Each world draws K development winters, then runs the planned interval (whole-week blocks, all sites together) on them."""
    rng = np.random.default_rng(seed)
    z = pd.DataFrame({"winter": p.winter, "week": (p.date.dt.day_of_year // block_days), "a": (p[against] - p.y) ** 2, "m": (p[model] - p.y) ** 2, "y": p.y})
    by = {w: g.groupby("week")[["a", "m", "y"]].sum().to_numpy() for w, g in z.groupby("winter")}
    winters, out = list(by), []
    for k in test_winters:
        win = lose = 0
        events = []
        for _ in range(worlds):
            b = np.vstack([by[w] for w in rng.choice(winters, size=k, replace=False)])
            s = b[rng.integers(len(b), size=(draws, len(b)))].sum(axis=1)
            lo, hi = np.quantile(s[:, 0] - s[:, 1], [0.025, 0.975])
            win += lo > 0
            lose += hi < 0
            events.append(b[:, 2].sum())
        out.append({"test_winters": int(k), "clear_yes": win / worlds, "clear_no": lose / worlds, "median_events": float(np.median(events))})
    return out
