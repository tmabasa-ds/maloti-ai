"""Checking daily snowfall chances against reported dates, as docs/SNOWFALL_DATES_DESIGN.md says."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.evaluation import km_between

NEAR_KM = 60.0


def storms(rows: pd.DataFrame) -> pd.Series:
    """Storm number of each row. Rows whose days touch or are one day apart share a storm. `first` and `last` are dates."""
    r = rows.sort_values(["first", "last"])
    reach = r["last"].cummax().shift(1)
    return ((r["first"] - reach).dt.days > 1).cumsum().reindex(rows.index)


def areas(rows: pd.DataFrame, days: pd.DataFrame, sites: pd.DataFrame, models: list[str]) -> dict:
    """place -> {model: share of days in the record with a lower or equal area chance}, by the UTC day the snow fell (the forecast's own date)."""
    out = {}
    for place, g in rows.groupby("place"):
        at = g.iloc[0]
        near = sites.site_id if pd.isna(at.latitude) else sites.site_id[[km_between(at.latitude, at.longitude, y, x) <= NEAR_KM for y, x in zip(sites.latitude, sites.longitude, strict=True)]]
        if len(near) == 0:
            continue
        mean = days[days.site_id.isin(near)].groupby("date")[models].mean()
        mean.index = mean.index - pd.Timedelta(days=1)  # the row for D holds the forecast issued at 00 UTC on D-1
        out[place] = mean.rank(pct=True)
    return out


def best(rows: pd.DataFrame, storm: pd.Series, rank: dict, models: list[str], shift: pd.Series | None = None) -> pd.DataFrame:
    """Highest day rank of each storm for each model, over its reported days and places. `shift` moves whole storms by days."""
    got = []
    for i, r in rows.iterrows():
        if r.place not in rank:
            continue
        move = pd.Timedelta(days=0 if shift is None else int(shift[storm[i]]))
        got.append(rank[r.place][models].reindex(pd.date_range(r["first"] + move, r["last"] + move)).max().rename(storm[i]))
    return pd.DataFrame(got).groupby(level=0).max().dropna()


def by_chance(rows: pd.DataFrame, storm: pd.Series, rank: dict, model: str, cuts: tuple, draws: int, seed: int) -> dict:
    """Share of storms a forecast with no knowledge would find: storms moved to random days of the record in the same calendar month."""
    rng, some = np.random.default_rng(seed), next(iter(rank.values()))[model]
    pool = {m: some.index[some.index.month == m] for m in range(5, 10)}
    first = rows.groupby(storm)["first"].min()
    place = {}
    for i, r in rows.iterrows():
        if r.place in rank:
            place.setdefault(storm[i], []).append((rank[r.place][model].to_dict(), (r["first"] - first[storm[i]]).days, (r["last"] - first[storm[i]]).days))
    hits = np.zeros((draws, len(cuts)))
    for k in range(draws):
        top = [max((d.get(day + pd.Timedelta(days=j), 0) for d, a, b in parts for j in range(a, b + 1)), default=0)
               for s, parts in place.items() for day in [pool[first[s].month][rng.integers(len(pool[first[s].month]))]]]
        hits[k] = [(np.array(top) > 1 - c).mean() for c in cuts]
    return {str(c): {"mean": float(hits[:, j].mean()), "95pct": [float(v) for v in np.quantile(hits[:, j], [0.025, 0.975])]} for j, c in enumerate(cuts)}
