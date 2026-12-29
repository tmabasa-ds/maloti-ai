"""Snowfall 2 with ECMWF's reconstructed weather in place of its forecast, as docs/SNOWFALL_STAND_IN_DESIGN.md says.

    python scripts/data/snowfall_stand_in.py fetch --era-dir E
    python scripts/data/snowfall_stand_in.py tables --era-dir E --work W   # after `snowfall2_run.py tables`, which leaves season.pkl and record.pkl in W
    python scripts/data/snowfall_stand_in.py main  --work W                # 2000 to 2015
    python scripts/data/snowfall_stand_in.py tough --work W                # is ERA5 as hard a rival as the real forecast?
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from maloti import review, snowfall2
from maloti.protocol import load_protocol
from maloti.providers import era5

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from snowfall2_run import _joined  # noqa: E402

RESULT = DATA / "snowfall_stand_in.json"
SCORED, CHECKED = tuple(range(2000, 2016)), (2016, 2017, 2018, 2019, 2021, 2022)
MIXES = {"ours": ["full", "taught"], "noaa": ["full"], "own": ["own"], "taught": ["taught"], "both": ["own", "taught"]}
RECIPES = {"full": (snowfall2.FULL, ["full"], "full"), "own": (snowfall2.PLAIN, ["era5"], "era5"), "taught": (snowfall2.PLAIN, ["noaa", "era5"], "era5")}
TOUGH = {f"{k}_{s}": (snowfall2.PLAIN, ["noaa"] * (k == "taught") + [s], s) for k in ("own", "taught") for s in ("era5", "ifs")}


def tables(a) -> None:
    sites = pd.read_csv(DATA / "sites.csv")
    d = pd.concat([_joined([a.era_dir / f"era5_{y}.npz"], sites, era5.ground()) for y in era5.WINTERS], ignore_index=True)
    pd.to_pickle(snowfall2.ready(d), a.work / "era5.pkl")
    print(len(d), sorted(d.winter.unique()))


def _fit(job) -> tuple[str, pd.DataFrame]:
    name, (columns, learn, read), winters, scored, own_only, work = job
    if winters & scored or max(winters | scored) >= 2025:
        raise ValueError("A scored or sealed winter must not train a model")
    season = {**pd.read_pickle(work / "season.pkl"), "era5": pd.read_pickle(work / "era5.pkl")}
    record = pd.read_pickle(work / "record.pkl")
    held = lambda k: season[k] if k in ("full", "noaa") or not own_only else season[k][season[k].winter.isin(own_only)].reset_index(drop=True)  # noqa: E731
    m = snowfall2.TwoSteps(columns, load_protocol(ROOT / "protocol" / "protocol.json")).fit([held(k) for k in learn], record, winters)
    return name, snowfall2.window_days(record[record.winter.isin(scored)], season[read], m, name)


def run(recipes: dict, groups: list[set], own_only: tuple, work: Path) -> pd.DataFrame:
    out, t = None, {}
    with ProcessPoolExecutor(4) as ex:
        for name, d in ex.map(_fit, [(n, r, set(era5.WINTERS) - g, g, own_only, work) for n, r in recipes.items() for g in groups]):
            t.setdefault(name, []).append(d)
    for parts in t.values():
        d = pd.concat(parts, ignore_index=True)
        out = d if out is None else out.merge(d, how="outer", validate="1:1", on=["site_id", "winter", "opened", "closed", "fell", "date"])
    return out


def _error(p: pd.DataFrame, names) -> dict:
    return {m: float(((p[m] - p.y) ** 2).mean()) for m in names}


def _save(key: str, value: dict) -> None:
    rec = json.loads(RESULT.read_text()) if RESULT.exists() else {"schema": "maloti.snowfall_stand_in/1"}
    RESULT.write_text(json.dumps({**rec, key: value}, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps(value, indent=1, default=float))


def main_test(a, u) -> None:
    t = run(RECIPES, [set(SCORED[k::4]) for k in range(4)], (), a.work)
    pd.to_pickle(t, a.work / "stand_in.pkl")
    p = snowfall2.windows_from_days(t, MIXES).dropna().reset_index(drop=True)
    over = {r: review.compare(p, "ours", r, u["bootstrap_draws"], u["seed"]) for r in ("noaa", "own", "taught", "both")}
    best = min(("own", "taught", "both"), key=lambda r: over[r]["skill"])
    level = float(p.ours.sum() / p.y.sum())
    _save("main", {"windows": len(p), "snowfalls": int(p.y.sum()), "closing_days": int(p[p.y == 1].closed.nunique()), "error": _error(p, MIXES), "best_rival": best, "over": over,
                   "level": level, "clear_gain": over[best]["skill_95pct"][0] > 0, "level_right": 0.8 <= level <= 1.25,
                   "by_winter": {int(w): {"snowfalls": int(g.y.sum()), **_error(g, MIXES)} for w, g in p.groupby("winter")}})


def tough(a, u) -> None:
    t = run(TOUGH, [{y} for y in CHECKED], CHECKED, a.work)
    p = snowfall2.windows_from_days(t, {n: [n] for n in TOUGH}).dropna().reset_index(drop=True)
    e = _error(p, TOUGH)
    era, ifs = (min((f"{k}_{s}" for k in ("own", "taught")), key=e.get) for s in ("era5", "ifs"))
    _save("tough", {"windows": len(p), "snowfalls": int(p.y.sum()), "error": e, "best": [era, ifs], "era5_over_ifs": review.compare(p, era, ifs, u["bootstrap_draws"], u["seed"]),
                    "hard_enough": e[era] <= e[ifs], "by_winter": {int(w): _error(g, TOUGH) for w, g in p.groupby("winter")}})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["fetch", "tables", "main", "tough"])
    ap.add_argument("--era-dir", type=Path)
    ap.add_argument("--work", type=Path)
    a, u = ap.parse_args(argv), load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    if a.step == "fetch":
        a.era_dir.mkdir(parents=True, exist_ok=True)
        for y in era5.WINTERS:
            era5.fetch(y, a.era_dir / f"era5_{y}.npz")
    elif a.step == "tables":
        tables(a)
    else:
        {"main": main_test, "tough": tough}[a.step](a, u)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
