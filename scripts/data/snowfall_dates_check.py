"""Score daily snowfall chances against the reported dates, as docs/SNOWFALL_DATES_DESIGN.md says.

    python scripts/data/snowfall_dates_check.py --days /tmp/snowfall/days.pkl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import reported

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402

MODELS, CUTS, DRAWS, SEED = ["blend_days", "noaa", "season", "height_only"], (0.02, 0.05, 0.10), 2000, 42
LOGGED = [*range(2013, 2020), *range(2021, 2025)]
RESULT = DATA / "snowfall1_dates.json"


def found(b: pd.DataFrame) -> dict:
    return {str(c): {m: float((b[m] > 1 - c).mean()) for m in MODELS} for c in CUTS}


def edge(b: pd.DataFrame, against: str) -> dict:
    pick = np.random.default_rng(SEED).integers(len(b), size=(DRAWS, len(b)))
    out = {}
    for c in CUTS:
        d = (b[MODELS[0]] > 1 - c).to_numpy(float) - (b[against] > 1 - c).to_numpy(float)
        out[str(c)] = {"difference": float(d.mean()), "95pct": [float(v) for v in np.quantile(d[pick].mean(axis=1), [0.025, 0.975])]}
    return out


def called(rows: pd.DataFrame, days: pd.DataFrame) -> dict:
    """Of the highest days over the whole area, as many as there are reported days, how many lie on or beside a reported day."""
    mean = days.groupby("date")[MODELS].mean()
    mean.index = mean.index - pd.Timedelta(days=1)
    mean = mean[mean.index.year.isin(LOGGED) & mean.index.month.isin(range(5, 10))]
    said = {d for r in rows[rows["first"].dt.year.isin(LOGGED)].itertuples() for d in pd.date_range(r.first, r.last)} & set(mean.index)
    near = {d + pd.Timedelta(days=k) for d in said for k in (-1, 0, 1)}
    n = len(said)
    return {"reported_days": n, "days": len(mean), "by_chance": float(np.mean([d in near for d in mean.index])),
            "on_or_beside": {m: float(np.mean([d in near for d in mean[m].nlargest(n).index])) for m in MODELS},
            "of_top_half": {m: float(np.mean([d in near for d in mean[m].nlargest(n // 2).index])) for m in MODELS}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=Path, required=True)
    a = ap.parse_args(argv)
    days, sites = pd.read_pickle(a.days), pd.read_csv(DATA / "sites.csv")
    every = pd.read_csv(ROOT / "data" / "events" / "snowfall_dates.csv", parse_dates=["first", "last"])
    if not set(every["first"].dt.year) <= set(days.date.dt.year):
        raise SystemExit("A reported date lies in a winter without a forecast")
    rows = every[every.kind != "satellite"].reset_index(drop=True)
    storm = reported.storms(rows)
    rank = reported.areas(rows, days, sites, MODELS)
    b = reported.best(rows, storm, rank, MODELS)
    rec = {"schema": "maloti.snowfall1-dates/1", "rows": len(rows), "storms": int(storm.nunique()), "scored": len(b), "places_without_sites": sorted(set(rows.place) - set(rank)), "found": found(b),
           "by_chance": reported.by_chance(rows, storm, rank, MODELS[0], CUTS, DRAWS, SEED), "over_noaa": edge(b, "noaa"), "over_season": edge(b, "season"), "over_height_only": edge(b, "height_only"),
           "days_called": called(rows, days)}
    first = rows.groupby(storm)["first"].min()
    year = b.index.map(first).year
    rec["periods"] = {n: {"storms": int(k.sum()), "found": found(b[k])} for n, k in {"2000-2012": year <= 2012, "2013-2019": (year > 2012) & (year < 2020), "2021-2024": year > 2020}.items()}
    news = rows.kind.isin(["news", "compilation"]).groupby(storm).any()
    k = b.index.map(news).to_numpy(bool)
    rec["kinds"] = {n: {"storms": int(v.sum()), "found": found(b[v])} for n, v in {"in_news_or_compilation": k, "only_log_or_paper": ~k}.items()}
    rec["missed_at_5pct"] = [{"first": f"{first[i]:%Y-%m-%d}", "places": sorted(set(rows.place[storm == i])), "rank": b.loc[i].round(3).to_dict(),
                              "note": rows.note[storm == i].iloc[0]} for i in b.index[b[MODELS[0]] <= 0.95]]
    RESULT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
