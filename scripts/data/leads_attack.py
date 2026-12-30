"""Questions asked after the scores in data/practice/leads.json were known, for docs/LEAD_TIMES_RESULTS.md. Decides nothing.

    python scripts/data/leads_attack.py
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from leads_run import DATA, ROOT, sentinel

from maloti import blind, leads, review, round3
from maloti.protocol import load_protocol

M, RIVALS = leads.MODEL, (leads.NOAA, leads.ECMWF, leads.SATELLITE)


def removed(p: pd.DataFrame, r: str) -> float:
    return 1 - ((p[M] - p.y) ** 2).sum() / ((p[r] - p.y) ** 2).sum()


def without_best(p: pd.DataFrame, r: str, weeks: int = 3) -> float:
    week = p.winter * 100 + p.date.dt.day_of_year // 7
    gain = ((p[r] - p.y) ** 2 - (p[M] - p.y) ** 2).groupby(week).sum()
    return removed(p[~week.isin(gain.nlargest(weeks).index)], r)


def main() -> None:
    u, seen = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"], sentinel()
    top = pd.read_csv(DATA / "sites.csv").set_index("site_id").elevation_m
    for n in leads.LEADS:
        p = pd.read_csv(ROOT / "data" / "leads" / f"leads_{n}.csv.gz", parse_dates=["date"]).dropna(subset=[leads.ECMWF])
        own, s2 = p[p.y.notna()], round3.referee(p, seen)
        for name, q in (("sentinel2", s2), ("own_record", own), ("sentinel2, new snow", s2[s2.bare]), ("own_record, new snow", own[own.bare])):
            f = lambda v: " ".join(f"{x:+.0%}" for x in v)  # noqa: E731
            wd = [review.compare(q, M, r, u["bootstrap_draws"], u["seed"])["skill_95pct"] for r in RIVALS]
            c = review.calls(q, M)
            print(f"{n} {name:21s} NOAA, ECMWF, satellites: all {f(removed(q, r) for r in RIVALS)}",
                  f"| lowest by winters and days {f(w[0] for w in wd)} | without best 3 weeks {f(without_best(q, r) for r in RIVALS)}",
                  f"| 2021-24 {f(removed(q[q.winter < 2025], r) for r in RIVALS)} | 2025-26 {f(removed(q[q.winter >= 2025], r) for r in RIVALS)}",
                  f"| above 3000 m {f(removed(q[q.site_id.map(top) > 3000], r) for r in RIVALS)} | said/seen {q[M].mean() / q.y.mean():.2f} | right {c['right']:.0%} caught {c['caught']:.0%}")
    a, b = (round3.referee(pd.read_csv(ROOT / "data" / "leads" / f"leads_{n}.csv.gz", parse_dates=["date"]), seen) for n in (1, 5))
    j = a.merge(b[[*leads.KEY, M]], on=leads.KEY, suffixes=("", "_5"))
    print("one-day against five-day, error removed:",
          blind.versus(j.rename(columns={f"{M}_5": "five"}), "five", 2000, 1)["removed_95pct"], "rank agreement", round(float(np.corrcoef(j[M], j[f"{M}_5"])[0, 1]), 2))


if __name__ == "__main__":
    main()
