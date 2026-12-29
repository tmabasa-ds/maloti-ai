"""Snowfall 2, exam C: the chance that somebody reports snow, taught on May to September and judged on April and October.

    python scripts/data/snowfall2_reports.py --work W     # after `snowfall2_run.py tables`
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from maloti import review
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import ROOT  # noqa: E402
from snowfall2_run import IFS, _save  # noqa: E402

EVENTS, FIRST_LOG, NO_LOG = ROOT / "data" / "events", 2013, (2022, 10)


def region(d: pd.DataFrame) -> pd.DataFrame:
    """One row per UTC day of snow (the day before the forecast's target morning)."""
    q = d.assign(mm=np.expm1(d.snow_log), cold=d.precip_mm.where(d.temp_min_c < 1, 0), some=np.expm1(d.snow_log) > 0.2).groupby("date")
    o = pd.DataFrame({"mean": np.log1p(q.mm.mean()), "max": np.log1p(q.mm.max()), "some": q.some.mean(), "cold": np.log1p(q.cold.mean()), "wet": np.log1p(q.precip_mm.max()),
                      "low": q.temp_min_c.mean() / 5})
    before = o["mean"].shift(1).where(o.index.to_series().diff().dt.days == 1)
    o["before"] = before.fillna(0)
    o.index = o.index - pd.Timedelta(days=1)
    angle = 2 * np.pi * o.index.day_of_year / 365.25
    return o.assign(season_sin=np.sin(angle), season_cos=np.cos(angle))


def reported(name: str, days: pd.Index) -> np.ndarray:
    r = pd.read_csv(EVENTS / name, parse_dates=["first", "last"])
    r = r[r.kind != "satellite"]
    return np.any([(days >= a) & (days <= b) for a, b in zip(r["first"], r["last"], strict=True)], axis=0).astype(int)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    u = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    season, edge = pd.read_pickle(a.work / "season.pkl"), pd.read_pickle(a.work / "edge.pkl")
    p = {}
    for k in ("noaa", "ifs", "ens"):
        x = region(season[k])
        x = x[x.index.year >= FIRST_LOG]
        m = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=2000)).fit(x, reported("snowfall_dates.csv", x.index))
        at = region(edge[k])
        p[k] = pd.Series(m.predict_proba(at)[:, 1], index=at.index)
    t = pd.DataFrame(p).rename_axis("date").reset_index()
    t = t[t.date.dt.month.isin([4, 10]) & t.date.dt.year.isin(IFS) & ~((t.date.dt.year == NO_LOG[0]) & (t.date.dt.month == NO_LOG[1]))]
    t = t.dropna(subset=["noaa", "ifs"]).assign(version2=lambda d: (d.noaa + d.ifs) / 2, winter=lambda d: d.date.dt.year).reset_index(drop=True)
    t["y"] = reported("snowfall_dates_edge.csv", pd.Index(t.date))
    rec = {"days": len(t), "days_with_report": int(t.y.sum()), "usual": float(t.y.mean() * (1 - t.y.mean()))}
    for r in ("ifs", "ens", "noaa"):
        q = t.dropna(subset=[r]).reset_index(drop=True)
        rec[r] = {"days": len(q), "reports": int(q.y.sum()), "error": float(((q[r] - q.y) ** 2).mean()), "ours": float(((q.version2 - q.y) ** 2).mean()),
                  "over": review.compare(q, "version2", r, u["bootstrap_draws"], u["seed"]),
                  "ranking": {m: float(roc_auc_score(q.y, q[m])) for m in ("version2", r)}, "expected": {m: float(q[m].sum()) for m in ("version2", r)},
                  "reported_among_top_tenth": {m: float((q[m].rank(pct=True) > 0.9)[q.y == 1].mean()) for m in ("version2", r)}}
    rec["win"] = all(rec[r]["over"]["skill_95pct"][0] > 0 for r in ("ifs", "ens"))
    t.to_pickle(a.work / "reports.pkl")
    _save("reported_april_october", rec)
    print({k: rec[k] for k in ("days", "days_with_report", "usual", "win")})
    for r in ("ifs", "ens", "noaa"):
        print(r, rec[r])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
