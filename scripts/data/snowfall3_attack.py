"""Trying to break the check of Snowfall 3. Asked after its result was known. Decides nothing.

    python scripts/data/snowfall3_attack.py --work W    # W as left by snowfall3_run.py building and check
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from snowfall3_run import DATA, MIXES, PARTS, RIVALS_NOW, WINDOW, join_days, proto

from maloti import blind, snowfall2

RIVALS = ["version2", *RIVALS_NOW, "ecmwf3_both"]


def over(p: pd.DataFrame, rivals=RIVALS) -> dict:
    u = proto()["uncertainty"]
    q = p.rename(columns={"version3": blind.MODEL}).reset_index(drop=True)
    return {r: blind.versus(q, r, u["bootstrap_draws"], u["seed"]) for r in rivals}


def line(name: str, o: dict) -> dict:
    print(f"  {name:34s}", "  ".join(f"{r} {g['removed']:+.0%} [{g['removed_95pct'][0]:+.0%}, {g['removed_95pct'][1]:+.0%}]" for r, g in o.items()))
    return {r: [round(g["removed"], 4), *(round(x, 4) for x in g["removed_95pct"])] for r, g in o.items()}


def built(work: Path) -> dict[str, pd.DataFrame]:
    """The building winters, window by window, for each judge."""
    from snowfall3_run import BEFORE, sentinel

    per, out = pd.read_pickle(work / "building_days.pkl"), {}
    for k, w in {"own_record": pd.read_pickle(work / "record.pkl"), "sentinel2": sentinel(pd.read_csv(DATA / "sentinel2.csv.gz"))}.items():
        mine, days = {p: [x.merge(w[WINDOW], on=WINDOW) for x in v] for p, v in per.items()}, None
        for p in BEFORE:
            days = mine[p][0] if days is None else days.merge(mine[p][0], on=[*WINDOW, "date"], validate="1:1")
        before = snowfall2.windows_from_days(days, {"version2": ["full", "taught"], **{n: [p] for p, n in BEFORE.items()}})
        out[k] = join_days({p: mine[p] for p in PARTS}, MIXES).merge(before[[*WINDOW, "version2", *BEFORE.values()]], on=WINDOW, validate="1:1")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args()
    check, before, rec = pd.read_pickle(a.work / "check_windows.pkl"), built(a.work), {}
    for judge, p in check.items():
        print(f"\n{judge}")
        week = p.closed.dt.year * 100 + p.closed.dt.day_of_year // 7
        gain = ((p.ecmwf_ens_own - p.y) ** 2 - (p.version3 - p.y) ** 2).groupby(week).sum().sort_values(ascending=False)
        months = p.closed.dt.month
        parts = {"all": p, "2025": p[p.winter == 2025], "2026": p[p.winter == 2026], "without our best week": p[~week.isin(gain.index[:1])], "without our best three": p[~week.isin(gain.index[:3])],
                 "May and June": p[months <= 6], "July to September": p[months > 6], "windows of 1 to 3 days": p[(p.closed - p.opened).dt.days <= 3]}
        rec[judge] = {n: line(f"{n} ({int(q.y.sum())} snowfalls)", over(q)) for n, q in parts.items() if q.y.sum() > 0}
        if judge in before:
            b = before[judge]
            pooled = pd.concat([b[b.winter >= 2021], p], ignore_index=True)
            rec[judge]["with 2021 to 2024"] = line(f"with 2021 to 2024 ({int(pooled.y.sum())})", over(pooled))
        said = pd.cut(p.version3, [-0.01, 0.05, 0.2, 0.4, 0.6, 0.8, 1])
        t = p.groupby(said, observed=True).agg(windows=("y", "size"), said=("version3", "mean"), seen=("y", "mean")).round(3)
        print(t.to_string())
        rec[judge]["level"] = [{"said": f"{i.left:g} to {i.right:g}", **{k: float(v) for k, v in r.items()}} for i, r in t.iterrows()]
        rec[judge]["ranking"] = {m: round(float(_auc(p.y, p[m])), 4) for m in ("version3", "version2", *RIVALS_NOW)}
        print("  ranking (1 is perfect)", rec[judge]["ranking"])
    (DATA / "snowfall3_attack.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return 0


def _auc(y, p) -> float:
    r = pd.Series(np.asarray(p)).rank().to_numpy()
    y = np.asarray(y) == 1
    return (r[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum())


if __name__ == "__main__":
    raise SystemExit(main())
