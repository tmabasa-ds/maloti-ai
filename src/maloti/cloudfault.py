"""Does the cloud fault in NASA's snow map cost a forecast its accuracy? As written down in docs/CLOUD_FAULT_DESIGN.md.

One forecast, taught and fed by different daily snow records and otherwise identical: same places, weather, inputs and trees.

- map: what NASA's daily maps report (Terra, then Aqua where Terra is blank).
- blanked: the snow reader's record, kept only on mornings when NASA's maps reported something.
- full: the snow reader's record, including the mornings NASA's maps blanked.

`full` against `blanked` differs only in the blanked mornings, so it measures the cost of the blanking itself.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from maloti import mountain, round3, round5
from maloti.round4 import CLOUDY, KEY, SNOW
from maloti.schemas import ContractError

CLEAR_MIN, SNOW_MIN = 0.7, 0.05
FOLDS = 7
LAG, MAX_AGE = 2, 7
ARMS = {"map": ("map", "map"), "blanked": ("blanked", "blanked"), "full": ("full", "full"),  # (record that teaches, record it is fed)
        "full_label_only": ("full", "blanked"), "full_looks_only": ("blanked", "full")}
WEATHER = [f"site_{c}" for c in mountain.FEATURES] + ["gefs_swe_mm"]
PLACE = ["elevation_m", "slope_deg", "aspect_sin", "aspect_cos", "season_sin", "season_cos"]
LOOKS = ["share", "age", "near_share", "region_share", "share_before", "gap_before", "new_snow", "thaw", "share_left"]
INPUTS = WEATHER + PLACE + LOOKS


def map_record(terra: pd.DataFrame, aqua: pd.DataFrame) -> pd.DataFrame:
    """The daily record a user of NASA's maps would build: snow is NDSI 0.1 or more, on mornings with 70% of the ground reported."""
    def one(f):
        share = f.snow_pixel_share_ndsi10 / f.valid_fraction.where(f.valid_fraction >= CLEAR_MIN)
        return pd.Series(share.to_numpy(), index=pd.MultiIndex.from_arrays([f.site_id, pd.to_datetime(f.date)], names=KEY))
    share = one(terra).combine_first(one(aqua)).rename("share").reset_index()
    return share.assign(y=(share.share >= SNOW_MIN).astype(float).where(share.share.notna()))


def fold_of(winters) -> dict[int, int]:
    return {w: i % FOLDS for i, w in enumerate(sorted(winters))}


def read(readers: round5.Readers, held: set[int]) -> pd.DataFrame:
    """The snow reader's record. Each winter's reader saw neither that winter nor any winter in `held`."""
    parts = []
    for w in np.unique(readers.winter):
        rows, without = readers.day[readers.winter == w], frozenset({w, *held}) & readers.known
        p = readers._model(without).predict_proba(rows[readers.inputs])
        y = np.where(p[:, CLOUDY] >= 0.5, np.nan, (p[:, SNOW] >= p[:, 1]).astype(float))
        share = np.clip(readers._amount(without).predict(rows[readers.inputs]), 0, 1)
        parts.append(rows[KEY].assign(y=y, share=np.where(np.isnan(y), np.nan, share)))
    return pd.concat(parts, ignore_index=True)


def blank(full: pd.DataFrame, nasa: pd.DataFrame) -> pd.DataFrame:
    seen = full[KEY].merge(nasa[[*KEY, "y"]], on=KEY, how="left", validate="1:1").y.notna().to_numpy()
    return full.assign(y=full.y.where(seen), share=full.share.where(seen))


def looks(record: pd.DataFrame, weather: pd.DataFrame, sites: pd.DataFrame, winter_of) -> pd.DataFrame:
    """What `record` says up to two days before D, and what the forecasts say has happened since."""
    ids = pd.Index(sites.site_id)
    near = np.exp(-round3.distances(sites) / round3.NEAR_KM) * ~np.eye(len(ids), dtype=bool)
    none, parts = float(LAG + MAX_AGE), []
    for w, f in weather.groupby(winter_of(weather.date)):
        g = record[winter_of(record.date) == w]
        days = pd.date_range(f.date.min() - pd.Timedelta(days=1), f.date.max())
        seen = round3._grid(g, "share", days, ids)
        last, age = round3._last(seen, LAG, MAX_AGE)
        has = ~np.isnan(age)
        age_f, s = np.where(has, age, none), np.nan_to_num(last)
        row = np.arange(len(days), dtype=float)[:, None]
        when = pd.DataFrame(np.where(seen.notna(), row, np.nan), index=days, columns=ids)
        prev, prev_row = (x.ffill().shift(1).where(seen.notna()).fillna(-1).where(seen.notna()) for x in (seen, when))
        before, before_row = (round3._last(x, LAG, MAX_AGE)[0] for x in (prev, prev_row))
        known = has & (np.nan_to_num(before_row, nan=-1) >= 0)
        weight = np.where(has, np.exp(-(age_f - LAG) / round3.NEAR_DAYS), 0)
        v = {c: round3._grid(f, f"site_{c}", days, ids).to_numpy() for c in ("snow_24h_mm", "snow_last_6h_mm", "thaw_24h", "thaw_last_6h")}
        thaw = round3.since(v["thaw_24h"], v["thaw_last_6h"], age_f)

        def mean(k, s=s, weight=weight):
            t = weight @ k
            return (s * weight) @ k / np.where(t > 1e-9, t, 1)
        out = {"share": s, "age": age_f, "near_share": mean(near), "region_share": mean(np.ones_like(near)), "share_before": np.where(known, before, 0),
               "gap_before": np.where(known, np.minimum(row - before_row, 2 * none), 2 * none),
               "new_snow": round3.since(v["snow_24h_mm"], v["snow_last_6h_mm"], age_f), "thaw": thaw, "share_left": s * np.exp(-thaw / round3.FADE_DEGREE_DAYS)}
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), **{k: x.ravel().astype("float32") for k, x in out.items()}}))
    return pd.concat(parts, ignore_index=True)


def base_table(weather: pd.DataFrame, sites: pd.DataFrame, winter_of) -> pd.DataFrame:
    d = weather[[*KEY, *WEATHER]].merge(sites, on="site_id", validate="m:1")
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    return d.assign(season_sin=np.sin(angle), season_cos=np.cos(angle), winter=winter_of(d.date).to_numpy()).sort_values(KEY, ignore_index=True)


def fold_chances(base: pd.DataFrame, records: dict[str, pd.DataFrame], weather, sites, winter_of, held: set[int], proto, arms: dict = ARMS) -> pd.DataFrame:
    """Chances of snow for every row of the held winters, from each arm, taught only by the other winters."""
    tables, labels = {}, {}
    for n, r in records.items():
        t = base.merge(looks(r, weather, sites, winter_of), on=KEY, how="left", validate="1:1")
        if len(t) != len(base) or t[INPUTS].isna().any().any():
            raise ContractError("Missing inputs; no imputation")
        tables[n] = t[INPUTS].astype("float32")
        labels[n] = base[KEY].merge(r[[*KEY, "y"]], on=KEY, how="left", validate="1:1").y.to_numpy()
    out = base.winter.isin(held).to_numpy()
    p = base.loc[out, [*KEY, "winter", "elevation_m"]].reset_index(drop=True)
    for n, (teach, feed) in arms.items():
        rows = ~out & ~np.isnan(labels[teach])
        m = HistGradientBoostingClassifier(**{**proto["models"]["boosting"], **round5.DEEP}, early_stopping=False)
        p[n] = m.fit(tables[feed][rows], labels[teach][rows].astype(int)).predict_proba(tables[feed][out])[:, 1]
    return p


def on_judge(p: pd.DataFrame, judge: pd.DataFrame) -> pd.DataFrame:
    """Chances joined to what a sharper satellite saw, on mornings it saw at least 70% of the ground."""
    j = judge[judge.valid_fraction >= CLEAR_MIN].assign(date=lambda f: pd.to_datetime(f.date))
    m = p.merge(j[[*KEY, "snow_share"]], on=KEY, validate="1:1")
    return m.assign(y=(m.snow_share >= SNOW_MIN).astype(int))


def blanking(nasa: pd.DataFrame, judge: pd.DataFrame, winter_of, draws: int, seed: int) -> dict:
    """How often NASA's maps report anything, on mornings a sharper satellite saw clearly: bare ground, snow, and more than half under snow."""
    m = judge[judge.valid_fraction >= CLEAR_MIN].assign(date=lambda f: pd.to_datetime(f.date)).merge(nasa[[*KEY, "y"]], on=KEY, how="left", validate="1:1")
    kinds = {"bare": m.snow_share < SNOW_MIN, "snow": m.snow_share >= SNOW_MIN, "heavy": m.snow_share > 0.5}
    w = winter_of(m.date)
    n = pd.DataFrame({k: v.groupby(w).sum() for k, v in kinds.items()})
    r = pd.DataFrame({k: (v & m.y.notna()).groupby(w).sum() for k, v in kinds.items()})
    pick = np.random.default_rng(seed).integers(len(n), size=(draws, len(n)))
    share = lambda k: r[k].to_numpy()[pick].sum(1) / np.maximum(n[k].to_numpy()[pick].sum(1), 1)  # noqa: E731
    out = {k: {"mornings": int(n[k].sum()), "reported": float(r[k].sum() / max(n[k].sum(), 1))} for k in kinds}
    return out | {f"{k}_over_bare_95pct": [float(q) for q in np.quantile(share(k) / share("bare"), [0.025, 0.975])] for k in ("snow", "heavy")}


def ranking(r: pd.DataFrame, draws: int, seed: int) -> dict:
    """Area under the ROC curve of each arm, and how much `full` gains on `blanked` when whole winters are resampled."""
    groups, rng = [g for _, g in r.groupby("winter")], np.random.default_rng(seed)
    gain = []
    for _ in range(draws):
        q = pd.concat([groups[i] for i in rng.integers(len(groups), size=len(groups))])
        if 0 < q.y.mean() < 1:
            gain.append(roc_auc_score(q.y, q.full) - roc_auc_score(q.y, q.blanked))
    return {"auc": {n: float(roc_auc_score(r.y, r[n])) for n in ARMS}, "gain_95pct": [float(v) for v in np.quantile(gain, [0.025, 0.975])]}
