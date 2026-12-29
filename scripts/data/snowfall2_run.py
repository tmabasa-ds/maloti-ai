"""Snowfall 2, as docs/SNOWFALL_2_DESIGN.md says.

    python scripts/data/snowfall2_run.py tables --gefs-dir G --ecmwf-dir E --edge-dir X --work W
    python scripts/data/snowfall2_run.py fresh  --work W    # exam A: April and October, Sentinel-2
    python scripts/data/snowfall2_run.py used   --work W    # exam B: 2021 to 2024, May to September

G holds gefs_YYYY.npz, E ifs_ and ens_YYYY.npz (May to September), X the same names with _04 and _10 (April, October) from the same readers.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import ecmwf_rival, mountain, review, round7, snowfall, snowfall2
from maloti.protocol import load_protocol
from maloti.providers import gefs

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import Data, read_all  # noqa: E402

RESULT, EDGE = DATA / "snowfall2.json", DATA / "sentinel2_edge.csv.gz"
IFS, ENS, SENTINEL = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024), (2018, 2019, 2021, 2022, 2023, 2024), (2017, 2018, 2019, 2021, 2022, 2023, 2024)
NOAA = tuple(y for y in range(2000, 2025) if y != 2020)
MIXES = {"version2": ["full", "taught"], "full": ["full"], "ifs_own": ["ifs_own"], "ens_own": ["ens_own"], "ifs_taught": ["ifs_taught"], "ens_taught": ["ens_taught"]}
RIVALS = ["ifs_own", "ens_own", "ifs_taught", "ens_taught"]


def _ground(name: str) -> np.ndarray:
    return pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()


def _joined(paths: list[Path], sites: pd.DataFrame, ground: np.ndarray) -> pd.DataFrame:
    """Forecast inputs from files that follow each other without a gap, so that the snowpack and the fading memories carry on."""
    parts = [aw.load(p) for p in paths]
    both = {k: np.concatenate([p[k].astype(float) for p in parts]) for k in ("precip", "temp")}
    return ecmwf_rival.features({"runs": parts[0]["runs"].append([p["runs"] for p in parts[1:]]), **both}, ground, sites)


def _full(paths: list[Path], sites: pd.DataFrame, work: Path) -> pd.DataFrame:
    """The same for the inputs of version 1, with wind and moisture."""
    path = paths[0]
    if len(paths) > 1:
        got = [gefs.load_season(p) for p in paths]
        meta = {**got[0][0], "runs": sum((list(m["runs"]) for m, _ in got), []), "incomplete_runs": sum((list(m.get("incomplete_runs", [])) for m, _ in got), [])}
        raw = [np.load(p) for p in paths]
        path = work / f"joined_{paths[0].stem}.npz"
        np.savez_compressed(path, meta=json.dumps(meta), **{k: np.concatenate([z[k] for z in raw]) for k in raw[0].files if k != "meta"})
    return snowfall.daily(mountain.season_features(path, sites, _ground("gefs")), sites)


def _edge_job(job):
    kind, year, month, a = job
    sites, g = pd.read_csv(DATA / "sites.csv"), json.loads((DATA / "ai_weather1_grounds.json").read_text())
    source = "gefs" if kind in ("full", "noaa") else kind
    edge = a.edge_dir / f"{source}_{year}_{month:02d}.npz"
    if not edge.exists():
        print("missing", edge.name, flush=True)
        return kind, None
    season = (a.gefs_dir if source == "gefs" else a.ecmwf_dir) / f"{source}_{year}.npz"
    paths = [edge] if month == 4 else [season, edge]
    d = _full(paths, sites, a.work) if kind == "full" else _joined(paths, sites, _ground(g[source]["ground"]))
    return kind, d[d.date.dt.month == month]


def tables(a, proto) -> None:
    data = Data(str(a.gefs_dir), proto, max(round7.EXAM))
    g = json.loads((DATA / "ai_weather1_grounds.json").read_text())
    season = {"full": snowfall.daily(data.weather, data.sites)}
    for kind, source, years, folder in (("noaa", "gefs", NOAA, a.gefs_dir), ("ifs", "ifs", IFS, a.ecmwf_dir), ("ens", "ens", ENS, a.ecmwf_dir)):
        season[kind] = pd.concat([_joined([folder / f"{source}_{y}.npz"], data.sites, _ground(g[source]["ground"])) for y in years], ignore_index=True)
    pd.to_pickle({k: snowfall2.ready(v) for k, v in season.items()}, a.work / "season.pkl")
    pd.to_pickle(snowfall.windows(snowfall.looks_read(data.readers.read(None)), snowfall.MAX_DAYS), a.work / "record.pkl")
    jobs = [(k, y, m, a) for k in ("full", "noaa", "ifs", "ens") for y in (IFS if k != "ens" else ENS) for m in (4, 10)]
    with ProcessPoolExecutor(4) as ex:
        got = [r for r in ex.map(_edge_job, jobs) if r[1] is not None]
    edge = {k: snowfall2.ready(pd.concat([d for n, d in got if n == k], ignore_index=True)) for k in season}
    pd.to_pickle(edge, a.work / "edge.pkl")
    print({k: (len(season[k]), len(edge[k]), sorted(edge[k].winter.unique())) for k in season})


def _fit(job):
    """name, columns, forecasts learned from, winters learned from, forecast read, where to read it, windows judged."""
    name, columns, learn, winters, read, work, where, judged = job
    season, record = pd.read_pickle(work / "season.pkl"), pd.read_pickle(work / "record.pkl")
    at = pd.read_pickle(work / "edge.pkl")[read] if where == "edge" else season[read]
    if where != "edge" and set(judged.winter) & winters:
        raise ValueError("A scored winter must not train a model")
    m = snowfall2.TwoSteps(columns, load_protocol(ROOT / "protocol" / "protocol.json")).fit([season[k] for k in learn], record, winters)
    return name, snowfall2.window_days(judged, at, m, name), at.assign(p=m.fell(at))[[*snowfall.KEY, "p"]], np.r_[m.g]


def recipes() -> dict:
    """name: (inputs, forecasts learned from, forecast read)"""
    return {"full": (snowfall2.FULL, ["full"], "full"), "taught": (snowfall2.PLAIN, ["noaa", "ifs"], "ifs"), "ifs_own": (snowfall2.PLAIN, ["ifs"], "ifs"),
            "ens_own": (snowfall2.ENSEMBLE, ["ens"], "ens"),
            "ifs_taught": (snowfall2.PLAIN, ["noaa", "ifs"], "ifs"), "ens_taught": (snowfall2.PLAIN, ["noaa", "ens"], "ens")}


def together(jobs: list) -> tuple[pd.DataFrame, dict, dict]:
    keys, t, daily, second = ["site_id", "winter", "opened", "closed", "fell", "date"], {}, {}, {}
    with ProcessPoolExecutor(4) as ex:
        for name, days, p, g in ex.map(_fit, jobs):
            t.setdefault(name, []).append(days)
            daily.setdefault(name, []).append(p)
            second[name] = [round(float(v), 3) for v in g]
    out = None
    for parts in t.values():
        d = pd.concat(parts, ignore_index=True)
        out = d if out is None else out.merge(d, on=keys, how="outer", validate="1:1")
    return out, daily, second


def judge(p: pd.DataFrame, u: dict) -> dict:
    """Each comparison uses every window both sides have. The best rival is the one our model gains least on."""
    p = p.dropna(subset=["version2"]).reset_index(drop=True)
    shared = lambda q, m: q.dropna(subset=[m])  # noqa: E731
    err = lambda q: {m: [float(((shared(q, m)[x] - shared(q, m).y) ** 2).mean()) for x in (m, "version2")] for m in MIXES if len(shared(q, m))}  # noqa: E731
    over = {r: review.compare(shared(p, r).reset_index(drop=True), "version2", r, u["bootstrap_draws"], u["seed"]) for r in ["full", *RIVALS]}
    best = min(RIVALS, key=lambda r: over[r]["skill"])
    level = float(p.version2.sum()) / max(int(p.y.sum()), 1)
    return {"windows": len(p), "snowfalls": int(p.y.sum()), "closing_days_with_snowfall": int(p[p.y == 1].closed.nunique()),
            "years": sorted(int(w) for w in p.winter.unique()), "error_and_ours": err(p),
            "expected": {m: float(p[m].sum()) for m in MIXES}, "snowfalls_shared": {m: int(shared(p, m).y.sum()) for m in MIXES}, "best_rival": best, "over": over, "level": level,
            "clear_over_best": over[best]["skill_95pct"][0] > 0,
            "by_year": [{"year": int(w), "windows": len(g), "snowfalls": int(g.y.sum()), "error_and_ours": err(g)} for w, g in p.groupby("winter")]}


def show(name: str, r: dict) -> None:
    print(f"\n{name}: {r['windows']} windows, {r['snowfalls']} snowfalls on {r['closing_days_with_snowfall']} closing days, level {r['level']:.2f}")
    print("  error x100000", {k: [round(x * 1e5, 1) for x in v] for k, v in r["error_and_ours"].items()}, "\n  expected", {k: round(v) for k, v in r["expected"].items()})
    for k, g in r["over"].items():
        print(f"  version2 over {k}: {g['skill']:+.3f} {np.round(g['skill_95pct'], 3)} years {g['winters_better']}/{g['winters']}", "<- best rival" if k == r["best_rival"] else "")


def _save(key: str, value: dict) -> None:
    rec = json.loads(RESULT.read_text()) if RESULT.exists() else {"schema": "maloti.snowfall2/1"}
    RESULT.write_text(json.dumps({**rec, key: value}, indent=1, default=float) + "\n", encoding="utf-8")


def edge_windows() -> pd.DataFrame:
    """Sentinel-2 windows that open and close in the same April or October."""
    looks = snowfall.looks_sentinel(pd.read_csv(EDGE))
    return pd.concat([snowfall.windows(looks[looks.date.dt.month == m], snowfall.SENTINEL_MAX_DAYS) for m in (4, 10)], ignore_index=True)


def fresh(a, proto) -> None:
    w = edge_windows()
    t, daily, second = together([(n, c, learn, set(NOAA), read, a.work, "edge", w) for n, (c, learn, read) in recipes().items()])
    pd.to_pickle((t, daily), a.work / "fresh.pkl")
    r = judge(snowfall2.windows_from_days(t, MIXES), proto["uncertainty"])
    enough = r["snowfalls"] >= 100 and r["closing_days_with_snowfall"] >= 8
    r |= {"windows_seen": len(w), "second_step": second, "conditions": {"clear_over_best_rival": r["clear_over_best"], "level_right": bool(0.8 <= r["level"] <= 1.25), "enough_snow": enough}}
    r["verdict"] = "cannot decide" if not enough else "met" if all(r["conditions"].values()) else "missed"
    _save("april_october", r)
    show("April and October, Sentinel-2", r)
    print(r["conditions"], r["verdict"].upper())


def used(a, proto) -> None:
    record, s2 = pd.read_pickle(a.work / "record.pkl"), read_all(("sentinel2",))
    judges = {"sentinel2": snowfall.windows(snowfall.looks_sentinel(s2), snowfall.SENTINEL_MAX_DAYS), "own_record": record}
    w = pd.concat([v[v.winter.isin(round7.EXAM)].assign(judge=k) for k, v in judges.items()], ignore_index=True)
    past, jobs = {y for y in NOAA if y < round7.LAST_TAUGHT}, []
    every = w.drop_duplicates(["site_id", "opened", "closed", "fell"]).drop(columns="judge")
    for n, (c, learn, read) in recipes().items():
        if n in ("full", "taught"):
            jobs.append((n, c, learn, past, read, a.work, "season", every))
        else:
            jobs += [(n, c, learn, set(NOAA) - {y}, read, a.work, "season", every[every.winter == y]) for y in round7.EXAM]
    t, daily, _ = together(jobs)
    pd.to_pickle((t, daily), a.work / "used.pkl")
    p, rec = snowfall2.windows_from_days(t, MIXES), {}
    for k in judges:
        rec[k] = judge(p.merge(w[w.judge == k][["site_id", "opened", "closed", "fell"]], on=["site_id", "opened", "closed", "fell"]), proto["uncertainty"])
        show(f"2021 to 2024, {k}", rec[k])
    _save("used_winters", rec)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["tables", "fresh", "used"])
    for n in ("gefs-dir", "ecmwf-dir", "edge-dir"):
        ap.add_argument(f"--{n}", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    {"tables": tables, "fresh": fresh, "used": used}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
