"""Snowfall 2, as docs/SNOWFALL_2_DESIGN.md says: the chance that snow falls on a day, and the chance that snow which fell is still seen
at the next clear look, learned together from what changed between clear looks.

Chance of a window = 1 - product over its days of (1 - fell x lasted). `fell` uses the forecast for that day alone. `lasted` uses the warmth forecast
for the days up to the closing look, the number of days, and the amount forecast to fall.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier

from maloti import ecmwf_rival, snowfall
from maloti.protocol import Protocol
from maloti.schemas import ContractError

KEY = snowfall.KEY
REGION = ["region_mean_log", "region_max_log"]
FULL = snowfall.AT_SITE + ["elevation_m", *REGION]
PLAIN = ecmwf_rival.columns("ifs") + REGION
ENSEMBLE = ecmwf_rival.columns("ens") + REGION
EM_ROUNDS, DRY_MM, KEEP_DRY = 3, 0.02, 0.1
LASTED_START = np.array([2.0, 0, 0, 0])


def ready(d: pd.DataFrame) -> pd.DataFrame:
    """Adds the region's snow, and `amount` and `melt` under one name for every forecast."""
    d = d.sort_values(KEY, ignore_index=True)
    site = "site_snow_log" in d
    d["amount"], d["melt"] = d["site_snow_log" if site else "snow_log"], d["site_melt_degree_days" if site else "melt_degree_days"]
    mm = np.expm1(d.amount).groupby(d.date)
    d["region_mean_log"], d["region_max_log"] = np.log1p(mm.transform("mean")), np.log1p(mm.transform("max"))
    return d


def lasting(d: pd.DataFrame, row: np.ndarray, which: np.ndarray) -> np.ndarray:
    """Inputs of the second step for each window day: one, warmth after that day up to the closing look, days left, amount."""
    end = np.cumsum(np.bincount(which))[which] - 1
    warmth, left = np.cumsum(d["melt"].to_numpy()[row]), end - np.arange(len(row))
    return np.column_stack([np.ones(len(row)), np.log1p(np.maximum(warmth[end] - warmth, 0)), left / 7, d.amount.to_numpy()[row]])


@dataclass
class Taught:
    """Inputs and answers of training windows, from one or more forecasts."""
    x: np.ndarray
    z: np.ndarray
    which: np.ndarray
    fell: np.ndarray
    weight: np.ndarray


def gather(sources: list[pd.DataFrame], record: pd.DataFrame, columns: list[str], winters: set, seed: int) -> Taught:
    """Windows of `winters` as each forecast saw them. Most windows with no snow forecast and none seen are dropped, and the rest of them count for more."""
    out, start = [], 0
    for d in sources:
        w, row, which = snowfall.days_of(record[record.winter.isin(winters)], d)
        y = w.fell.to_numpy()
        dry = (y == 0) & (np.bincount(which, np.expm1(d.region_mean_log.to_numpy()[row]), len(w)) < DRY_MM)
        use = ~dry | (np.random.default_rng(seed).random(len(w)) < KEEP_DRY)
        day = use[which]
        row, which = row[day], (np.cumsum(use) - 1)[which[day]]
        out.append((d[columns].to_numpy(float)[row], lasting(d, row, which), which + start, y[use], np.where(dry, 1 / KEEP_DRY, 1.0)[use]))
        start += int(use.sum())
    return Taught(*(np.concatenate(v) for v in zip(*out, strict=True)))


def curves(t: Taught, x: np.ndarray, rounds: int = 300) -> tuple[np.ndarray, np.ndarray]:
    """Both logistic curves by maximum likelihood of the windows, with a light pull towards zero (towards mostly lasting, for the second)."""
    k, n, hit = x.shape[1], len(t.fell), t.fell == 1

    def loss(v):
        b, g = v[:k + 1], v[k + 1:]
        fell, last = expit(x @ b[1:] + b[0]), expit(t.z @ g)
        q = np.clip(fell * last, 1e-12, 1 - 1e-9)
        none = np.bincount(t.which, np.log1p(-q), n)
        some = np.clip(1 - np.exp(none), 1e-12, 1)
        value = -(t.weight[hit] * np.log(some[hit])).sum() - (t.weight * none)[~hit].sum() + 0.5 * (b[1:] @ b[1:]) + 0.5 * (g - LASTED_START) @ (g - LASTED_START)
        slope = t.weight * np.where(hit, 1 - 1 / some, 1.0)
        by_q = slope[t.which] / (1 - q) * q
        a = by_q * (1 - fell)
        return value, np.concatenate([[a.sum()], x.T @ a + b[1:], t.z.T @ (by_q * (1 - last)) + g - LASTED_START])

    v = minimize(loss, np.concatenate([[-5], np.zeros(k), LASTED_START]), jac=True, method="L-BFGS-B", options={"maxiter": rounds}).x
    return v[:k + 1], v[k + 1:]


class TwoSteps:
    def __init__(self, columns: list[str], proto: Protocol):
        self.columns, self.proto = columns, proto

    def fit(self, sources: list[pd.DataFrame], record: pd.DataFrame, winters: set) -> TwoSteps:
        if max(winters) >= 2025:
            raise ContractError("Test winters must not train a model")
        t = gather(sources, record, self.columns, winters, self.proto["models"]["boosting"]["random_state"])
        self.mean, self.sd = t.x.mean(0), t.x.std(0) + 1e-9
        x = (t.x - self.mean) / self.sd
        self.b, self.g = curves(t, x)
        fell, last, hit = expit(x @ self.b[1:] + self.b[0]), expit(t.z @ self.g), t.fell[t.which] == 1
        rows, y = np.vstack([x, x]), np.repeat([1, 0], len(x))
        for _ in range(EM_ROUNDS):  # trees learn from how likely it is, given the looks, that snow fell on each day
            q = np.clip(fell * last, 1e-9, 1 - 1e-9)
            seen = np.where(hit, np.minimum(q / np.maximum(snowfall.join(q, t.which, len(t.fell))[t.which], 1e-12), 1), 0)
            given = seen + (1 - seen) * fell * (1 - last) / (1 - q)
            w = t.weight[t.which]
            self.trees = HistGradientBoostingClassifier(**self.proto["models"]["boosting"], early_stopping=False).fit(rows, y, sample_weight=np.r_[given * w, (1 - given) * w] + 1e-9)
            fell = self.trees.predict_proba(x)[:, 1]
        return self

    def fell(self, d: pd.DataFrame) -> np.ndarray:
        x = (d[self.columns].to_numpy(float) - self.mean) / self.sd
        return (expit(x @ self.b[1:] + self.b[0]) + self.trees.predict_proba(x)[:, 1]) / 2

    def lasted(self, z: np.ndarray) -> np.ndarray:
        return expit(z @ self.g)


def window_days(w: pd.DataFrame, d: pd.DataFrame, model: TwoSteps, name: str) -> pd.DataFrame:
    """`fell` and `lasted` for every day of every window that the forecast covers."""
    k, row, which = snowfall.days_of(w, d)
    out = k.loc[which, ["site_id", "winter", "opened", "closed", "fell"]].reset_index(drop=True)
    return out.assign(date=d.date.to_numpy()[row], **{f"{name}_fell": model.fell(d.iloc[row]), f"{name}_lasted": model.lasted(lasting(d, row, which))})


def windows_from_days(t: pd.DataFrame, mixes: dict[str, list[str]]) -> pd.DataFrame:
    """One row per window. A mix averages the parts' `fell` and their `lasted`, and is missing where a part has no forecast for one of the days."""
    mean = lambda parts, what: t[[f"{p}_{what}" for p in parts]].mean(axis=1, skipna=False)  # noqa: E731
    q = {m: np.log1p(-np.clip(mean(parts, "fell") * mean(parts, "lasted"), 0, 1 - 1e-9)) for m, parts in mixes.items()}
    keys = ["site_id", "winter", "opened", "closed", "fell"]
    g = t[keys].assign(**q).groupby(keys)
    days = (g[next(iter(mixes))].size().reset_index().pipe(lambda x: (x.closed - x.opened).dt.days)).to_numpy()
    out = g[list(mixes)].sum(min_count=1)
    held = g[list(mixes)].count().eq(days, axis=0)
    return (1 - np.exp(out.where(held))).reset_index().assign(y=lambda x: x.fell, date=lambda x: x.closed)
