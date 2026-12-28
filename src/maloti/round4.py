"""Round 4, as written down in docs/ROUND_4_DESIGN.md before any score was computed: read the snow hidden under the cloud mask.

`Readers` learn from Sentinel-2 to sort each site-morning into cloudy, clear without snow or clear with snow, from what MODIS
measured that day and nothing else. A winter is never read by a reader that saw it, or that saw the winter being scored.
"""
from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from maloti import practice, round3
from maloti.protocol import Protocol
from maloti.schemas import ContractError

CLEAR_MIN, SNOW_MIN = 0.7, 0.05
CLOUDY, BARE, SNOW = 0, 1, 2
KEY = ["site_id", "date"]
READ = ["read_snow", "read_age"]
NEAR_READ = ["near_read"]
CHOSEN, SATELLITE_ONLY, NO_TERRAIN = "maloti_4", "satellite_4", "no_terrain_4"
BLENDS = {CHOSEN: round3.FAIR[round3.CHOSEN] + READ + NEAR_READ, SATELLITE_ONLY: round3.FAIR[round3.SATELLITE_ONLY] + READ + NEAR_READ,
          NO_TERRAIN: round3.FAIR[round3.NO_TERRAIN] + READ + NEAR_READ}


def measured(terra: pd.DataFrame, aqua: pd.DataFrame, raw_terra: pd.DataFrame, raw_aqua: pd.DataFrame, first_sealed: int) -> pd.DataFrame:
    """One row per site-day with everything MODIS measured that day. Missing values stay missing."""
    out = None
    for name, f in (("t", terra), ("a", aqua), ("rt", raw_terra), ("ra", raw_aqua)):
        f = f.assign(date=pd.to_datetime(f.date)).drop(columns=["n_pixels", "ndsi_threshold"], errors="ignore")
        if f.date.dt.year.max() >= first_sealed:
            raise ContractError("Test winters must not be in the development data")
        f = f.set_index(KEY).add_prefix(f"{name}_")
        out = f if out is None else out.join(f, how="outer")
    return out.reset_index().sort_values(["date", "site_id"], ignore_index=True)


def seen_by(sentinel: pd.DataFrame) -> pd.DataFrame:
    s = sentinel.assign(date=pd.to_datetime(sentinel.date))
    kind = np.where(s.valid_fraction < CLEAR_MIN, CLOUDY, np.where(s.snow_share >= SNOW_MIN, SNOW, BARE))
    return s[KEY].assign(kind=kind)


class Readers:
    def __init__(self, day: pd.DataFrame, sentinel: pd.DataFrame, proto: Protocol):
        self.day, self.proto = day, proto
        self.inputs = [c for c in day if c not in KEY]
        self.winter = day.date.dt.year.to_numpy()
        self.taught = day.merge(seen_by(sentinel), on=KEY, validate="1:1")
        self.taught_winter = self.taught.date.dt.year.to_numpy()
        self.known = frozenset(np.unique(self.taught_winter))
        self._done: dict = {}

    def _model(self, without: frozenset):
        if without not in self._done:
            t = self.taught[~np.isin(self.taught_winter, list(without))]
            self._done[without] = HistGradientBoostingClassifier(**self.proto["models"]["boosting"], early_stopping=False).fit(t[self.inputs], t.kind)
        return self._done[without]

    def read(self, scored: int | None = None) -> pd.DataFrame:
        """Chance of cloud, and of snow given a clear view, for every site-day. Each winter's reader saw neither that winter nor `scored`."""
        parts = []
        for w in np.unique(self.winter):
            rows = self.day[self.winter == w]
            p = self._model(frozenset({w, scored}) & self.known).predict_proba(rows[self.inputs])
            parts.append(rows[KEY].assign(cloud=p[:, CLOUDY], snow=p[:, SNOW] / np.maximum(1 - p[:, CLOUDY], 1e-9)))
        r = pd.concat(parts, ignore_index=True)
        return r.assign(y=np.where(r.cloud >= 0.5, np.nan, (r.snow >= 0.5).astype(float)))


def looks(read: pd.DataFrame, sites: pd.DataFrame, lag: int, max_age: int) -> pd.DataFrame:
    """The last clear reading at each site known when the forecast is made, its age, and the same for near sites."""
    ids = pd.Index(sites.site_id)
    near = np.exp(-round3.distances(sites) / round3.NEAR_KM) * ~np.eye(len(ids), dtype=bool)
    none, parts = float(lag + max_age), []
    for _, g in read.groupby(read.date.dt.year):
        days = pd.date_range(g.date.min(), g.date.max())
        last, age = round3._last(round3._grid(g.assign(v=g.snow.where(g.y.notna())), "v", days, ids), lag, max_age)
        has = ~np.isnan(age)
        s = np.nan_to_num(last)
        weight = np.where(has, np.exp(-(np.nan_to_num(age) - lag) / round3.NEAR_DAYS), 0)
        total = weight @ near
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), "read_snow": s.ravel(), "read_age": np.where(has, age, none).ravel(),
                                   "near_read": ((s * weight) @ near / np.where(total > 1e-9, total, 1)).ravel()}))
    return pd.concat(parts, ignore_index=True)


def with_reading(d: pd.DataFrame, read: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """The round 3 table with the repaired label as `y` and the repaired looks added."""
    lag, max_age = proto.image_lag_days(proto.lead_days_primary), proto["persistence"]["max_age_days"]
    out = d.drop(columns="y").merge(read[[*KEY, "y"]], on=KEY, how="left", validate="1:1").merge(looks(read, sites, lag, max_age), on=KEY, how="left", validate="1:1")
    if out[READ + NEAR_READ].isna().any().any():
        raise ContractError("Missing round 4 inputs; no imputation")
    return out


_shared: dict = {}


def _share(*shared):
    _shared["all"] = shared


def _one(job):
    w, name, held, near = job
    tables, proto, blends, build = _shared["all"]
    d = tables[w if w in tables else None]
    cols = blends[name.rsplit("_", 1)[0]] if name.rsplit("_", 1)[0] in blends else practice.MODELS[name]
    train, test = d[(d.winter != w) & d.y.notna() & ~d.site_id.isin(near)], d[(d.winter == w) & (d.site_id.isin(held) if held else True)]
    return test.index, name, build(name, proto).fit(train[cols], train.y.astype(int)).predict_proba(test[cols])[:, 1]


def predict(tables: dict, proto: Protocol, blends: dict[str, list[str]] | None = None, names: Iterable[str] = ("raw_forecast",), workers: int = 4, build=practice.build,
            sites: pd.DataFrame | None = None, buffer_km: float = 15, kinds: tuple = ("logistic", "trees")) -> pd.DataFrame:
    """Leave-one-winter-out chances for every row. `tables` holds one table per winter that a reader learned from, and one under None for the rest.
    With `sites`, each chance also comes from a model that never saw that place or any site within `buffer_km`."""
    blends = BLENDS if blends is None else blends
    fit = [*names, *(f"{n}_{k}" for n in blends for k in kinds)]
    base = tables[None]
    got: dict = {n: np.full(len(base), np.nan) for n in fit}
    y = np.full(len(base), np.nan)
    winters = sorted(base.winter.unique())
    for w in winters:
        rows = (base.winter == w).to_numpy()
        y[rows] = tables[w if w in tables else None].y.to_numpy()[rows]
    groups: list = [((), ())]
    if sites is not None:
        km, region = pd.DataFrame(round3.distances(sites), index=sites.site_id, columns=sites.site_id), practice.regions(sites)
        groups = [(tuple(held), tuple(km.index[km[held].min(axis=1) <= buffer_km])) for held in (region.index[region == r] for r in sorted(region.unique()))]
    if any(not t.index.equals(pd.RangeIndex(len(base))) for t in tables.values()):
        raise ContractError("Tables must share one plain row order")
    with ProcessPoolExecutor(workers, initializer=_share, initargs=(tables, proto, blends, build)) as ex:
        for rows, name, p in ex.map(_one, [(w, n, *g) for n in fit for w in winters for g in groups]):
            got[name][rows] = p
    p = base[["site_id", "date", "winter", "elevation_m"]].assign(y=y, **{n: got[n] for n in names})
    return p.assign(**{n: sum(got[f"{n}_{k}"] for k in kinds) / len(kinds) for n in blends})


def shifted(p: pd.DataFrame, model: str, sentinel: pd.DataFrame) -> pd.Series:
    """`model` with its chances corrected by a two-number logistic curve fitted to Sentinel-2 on the other winters."""
    r = round3.referee(p[[*KEY, "winter", "y", model]], sentinel)
    x = lambda f: logit(f[model].clip(1e-5, 1 - 1e-5)).to_numpy()[:, None]  # noqa: E731
    out = pd.Series(np.nan, index=p.index)
    for w, g in p.groupby("winter"):
        t = r[r.winter != w]
        out[g.index] = LogisticRegression(C=1e6).fit(x(t), t.y).predict_proba(x(g))[:, 1]
    return out
