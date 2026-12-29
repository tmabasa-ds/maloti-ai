"""Round 6, as written down in docs/ROUND_6_DESIGN.md before any score was computed: trees alone, and what the snow reader made of
each of the latest days, clear or not."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from maloti import round3, round5
from maloti.protocol import Protocol
from maloti.round4 import KEY
from maloti.schemas import ContractError

DAYS = 5
DAILY = [f"day{k}_{c}" for k in range(DAYS) for c in ("cloud", "snow", "amount")]
BASE = round5.CANDIDATES[round5.CHOSEN]
CANDIDATES = {"trees": BASE, "daily": BASE + DAILY, "daily_wide": BASE + DAILY}
WIDE = {"max_iter": 800, "learning_rate": 0.03, "max_leaf_nodes": 63, "min_samples_leaf": 100, "max_features": 0.3}
SEEDS = 3


class Averaged:
    """The same trees grown from several seeds, chances averaged."""

    def __init__(self, settings: dict, seeds: int):
        self.settings, self.seeds = settings, seeds

    def fit(self, x, y):
        self.models = [HistGradientBoostingClassifier(**{**self.settings, "random_state": self.settings["random_state"] + i}, early_stopping=False).fit(x, y) for i in range(self.seeds)]
        return self

    def predict_proba(self, x):
        return np.mean([m.predict_proba(x) for m in self.models], axis=0)


def build(name: str, proto: Protocol):
    base = proto["models"]["boosting"]
    if name.removesuffix("_trees").endswith("wide"):
        return Averaged({**base, **WIDE}, SEEDS)
    return HistGradientBoostingClassifier(**{**base, **round5.DEEP}, early_stopping=False)


def daily(read: pd.DataFrame, lag: int) -> pd.DataFrame:
    """The reader's view of day D-lag and the four days before it. A day with no measurement, or before May, stays missing."""
    parts = []
    for _, g in read.groupby(read.date.dt.year):
        ids = pd.Index(sorted(g.site_id.unique()))
        days = pd.date_range(g.date.min(), g.date.max())
        grids = {c: round3._grid(g, c, days, ids) for c in ("cloud", "snow", "amount")}
        cols = {f"day{k}_{c}": v.shift(lag + k).to_numpy().ravel().astype("float32") for k in range(DAYS) for c, v in grids.items()}
        parts.append(pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), **cols}))
    return pd.concat(parts, ignore_index=True)


def with_days(d5: pd.DataFrame, read: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    out = d5.merge(daily(read, proto.image_lag_days(proto.lead_days_primary)), on=KEY, how="left", validate="1:1")
    if len(out) != len(d5):
        raise ContractError("Rows were lost")
    return out
