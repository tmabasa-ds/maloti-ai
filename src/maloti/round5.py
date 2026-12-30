"""Round 5, as written down in docs/ROUND_5_DESIGN.md before any score was computed: how much snow was left at the last clear
reading, and how much warmth and new snow the forecasts have shown since."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from maloti import practice, round3, round4
from maloti.protocol import Protocol
from maloti.round4 import CLOUDY, KEY
from maloti.schemas import ContractError

AMOUNT = ["amount", "amount_log", "near_amount"]
WARMTH = ["melt_snow_log", "melt_thaw", "amount_left"]
GRID_WARMTH = [f"grid_{c}" for c in WARMTH]
TREND = ["amount_before", "age_before"]
BASE = round4.BLENDS
CANDIDATES = {"amount": BASE[round4.CHOSEN] + AMOUNT, "amount_melt": BASE[round4.CHOSEN] + AMOUNT + WARMTH,
              "amount_melt_trend": BASE[round4.CHOSEN] + AMOUNT + WARMTH + TREND, "amount_melt_trend_deep": BASE[round4.CHOSEN] + AMOUNT + WARMTH + TREND}
SATELLITE_ONLY, NO_TERRAIN = "satellite_5", "no_terrain_5"
RIVALS = {SATELLITE_ONLY: BASE[round4.SATELLITE_ONLY] + AMOUNT + TREND, NO_TERRAIN: BASE[round4.NO_TERRAIN] + AMOUNT + GRID_WARMTH + TREND}
# Added after round 5 was scored: the chosen model has the deeper trees, so like-for-like rivals must have them too.
CHOSEN = "amount_melt_trend_deep"
DEEP_RIVALS = {f"{n}_deep": c for n, c in RIVALS.items()}
DEEP = {"max_iter": 500, "learning_rate": 0.03, "max_leaf_nodes": 31, "min_samples_leaf": 200}


class Readers(round4.Readers):
    """Round 4's readers, plus an estimate of the share of ground under snow."""

    def __init__(self, day: pd.DataFrame, sentinel: pd.DataFrame, proto: Protocol):
        super().__init__(day, sentinel, proto)
        s = sentinel.assign(date=pd.to_datetime(sentinel.date))[[*KEY, "snow_share"]]
        self.taught = self.taught.merge(s, on=KEY, validate="1:1")
        self._amounts: dict = {}

    def _amount(self, without: frozenset):
        if without not in self._amounts:
            t = self.taught[~np.isin(self.taught_winter, list(without)) & (self.taught.kind != CLOUDY)]
            self._amounts[without] = HistGradientBoostingRegressor(**self.proto["models"]["boosting"], early_stopping=False).fit(t[self.inputs], t.snow_share)
        return self._amounts[without]

    def read(self, scored: int | None = None) -> pd.DataFrame:
        r = super().read(scored)
        parts = []
        for w in np.unique(self.winter):
            rows = self.day[self.winter == w]
            parts.append(np.clip(self._amount(frozenset({w, scored}) & self.known).predict(rows[self.inputs]), 0, 1))
        return r.assign(amount=np.concatenate(parts))


def left(read: pd.DataFrame, weather: pd.DataFrame, sites: pd.DataFrame, lag: int, max_age: int, lead: int = 1) -> pd.DataFrame:
    """Snow left at the last clear reading, what the forecasts say has happened to it since, and the clear reading before that."""
    ids = pd.Index(sites.site_id)
    near = np.exp(-round3.distances(sites) / round3.NEAR_KM) * ~np.eye(len(ids), dtype=bool)
    none, parts = float(lag + max_age), []
    for w, g in read.groupby(read.date.dt.year):
        f = weather[weather.date.dt.year == w]
        if f.empty:
            continue
        days = pd.date_range(min(g.date.min(), f.date.min()), max(g.date.max(), f.date.max()))
        seen = round3._grid(g.assign(v=g.amount.where(g.y.notna())), "v", days, ids)
        last, age = round3._last(seen, lag, max_age)
        has = ~np.isnan(age)
        age_f, a = np.where(has, age, none), np.nan_to_num(last)
        # the reading before the last one: carry each morning's own previous clear reading forward with it
        row = np.arange(len(days), dtype=float)[:, None]
        when = pd.DataFrame(np.where(seen.notna(), row, np.nan), index=days, columns=ids)
        prev_value, prev_row = (x.ffill().shift(1).where(seen.notna()) for x in (seen, when))
        before, _ = round3._last(prev_value.fillna(-1).where(seen.notna()), lag, max_age)
        before_row, _ = round3._last(prev_row.fillna(-1).where(seen.notna()), lag, max_age)
        known = has & (np.nan_to_num(before_row, nan=-1) >= 0)
        weight = np.where(has, np.exp(-(age_f - lag) / round3.NEAR_DAYS), 0)
        total = weight @ near
        out = {"amount": a, "amount_log": np.log(a + 0.01), "near_amount": (a * weight) @ near / np.where(total > 1e-9, total, 1),
               "amount_before": np.where(known, before, 0), "age_before": np.where(known, np.minimum(row - before_row, 2 * none), 2 * none)}
        for height, prefix in (("site", ""), ("grid", "grid_")):
            v = {c: round3._grid(f, f"{height}_{c}", days, ids).to_numpy() for c in ("snow_24h_mm", "snow_last_6h_mm", "thaw_24h", "thaw_last_6h", *(round3.MID if lead > 1 else ()))}
            v = {c: 0.0 for c in round3.MID} | v
            thaw = round3.since(v["thaw_24h"], v["thaw_last_6h"] + v["thaw_mid"], age_f, lead)
            out |= {f"{prefix}melt_snow_log": np.log1p(round3.since(v["snow_24h_mm"], v["snow_last_6h_mm"] + v["snow_mid_mm"], age_f, lead)), f"{prefix}melt_thaw": thaw,
                    f"{prefix}amount_left": a * np.exp(-thaw / round3.FADE_DEGREE_DAYS)}
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), **{k: x.ravel() for k, x in out.items()}}))
    return pd.concat(parts, ignore_index=True)


def with_amount(d4: pd.DataFrame, read: pd.DataFrame, weather: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    lag, max_age = proto.image_lag_days(proto.lead_days_primary), proto["persistence"]["max_age_days"]
    out = d4.merge(left(read, weather, sites, lag, max_age, proto.lead_days_primary), on=KEY, how="left", validate="1:1")
    if out[[*AMOUNT, *WARMTH, *GRID_WARMTH, *TREND]].isna().any().any():
        raise ContractError("Missing round 5 inputs; no imputation")
    return out


def build(name: str, proto: Protocol):
    if name.endswith("_deep_trees"):
        return practice.HistGradientBoostingClassifier(**{**proto["models"]["boosting"], **DEEP}, early_stopping=False)
    return practice.build(name, proto)
