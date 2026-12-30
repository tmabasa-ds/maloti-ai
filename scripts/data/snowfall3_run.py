"""Snowfall 3, as docs/SNOWFALL_3_DESIGN.md says.

    python scripts/data/snowfall2_run.py tables --gefs-dir G --ecmwf-dir E --edge-dir X --work W   # the building winters' tables
    python scripts/data/snowfall3_run.py building --work W    # winters 2000 to 2024, each scored by models that did not learn from it
    python scripts/data/snowfall3_run.py teach --work W       # the finished model, taught on 2000 to 2024
    python scripts/data/snowfall3_run.py check                # 2025 and 2026, once, from committed files only
"""
from __future__ import annotations

import argparse
import json
import lzma
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import blind, ecmwf_rival, live, mountain, snowfall, snowfall2, snowfall3
from maloti.protocol import load_protocol
from maloti.providers import upper

sys.path.insert(0, str(Path(__file__).parent))
import snowfall2_run  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live"))
from daily import GROUNDS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA, HELD, MODELS = ROOT / "data" / "practice", ROOT / "data" / "blind", ROOT / "models" / "snowfall3"
BUILDING, CHECK = DATA / "snowfall3_building.json", DATA / "snowfall3_check.json"
WINTERS = tuple(y for y in range(2000, 2025) if y != 2020)
IFS = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024)
WINDOW = ["site_id", "winter", "opened", "closed", "fell"]
NOAA_IN, PLAIN_IN = snowfall2.FULL + snowfall3.AIR, snowfall2.PLAIN + snowfall3.AIR
# part: (inputs, extra inputs of the second step, forecasts learned from, forecast read)
PARTS = {"noaa3": (NOAA_IN, snowfall3.SHAPE_NOAA, ["full"], "full"), "ecmwf3": (PLAIN_IN, snowfall3.SHAPE_PLAIN, ["noaa", "ifs"], "ifs"),
         "ens3": (PLAIN_IN, snowfall3.SHAPE_PLAIN, ["noaa", "ens"], "ens")}
VERSION3 = ("noaa3", "ecmwf3")
BEFORE = {"full": "noaa_own", "taught": "ecmwf_taught", "ens_taught": "ecmwf_ens_taught", "ifs_own": "ecmwf_own", "ens_own": "ecmwf_ens_own"}  # version 2's parts and their names here
MIXES = {"version3": VERSION3, "noaa3": ("noaa3",), "ecmwf3": ("ecmwf3",), "ens3": ("ens3",), "ecmwf3_both": ("ecmwf3", "ens3")}
ENS = (2018, 2019, 2021, 2022, 2023, 2024)
HAS = {p: set(IFS if p in ("ecmwf3", "taught", "ifs_own") else ENS if "ens" in p else WINTERS) for p in (*PARTS, *BEFORE)}  # winters with a forecast to read
DRAWS = (None,)  # the seeds of the redraws of the storms taught on; None is every storm once


def proto():
    return load_protocol(ROOT / "protocol" / "protocol.json")


def ground(name: str) -> np.ndarray:
    return pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()


def air(source: str, winters, folder: Path = DATA) -> pd.DataFrame:
    sites, g = pd.read_csv(DATA / "sites.csv"), ground("gefs")  # one shape of the mountains for every forecast
    return pd.concat([snowfall3.air(upper.load(folder / f"air_{source}.npz", w), upper.runs_of(w), sites, g) for w in winters], ignore_index=True).dropna()


def tables(work: Path) -> dict[str, pd.DataFrame]:
    s = pd.read_pickle(work / "season.pkl")
    a = {"noaa": air("noaa", WINTERS), "ifs": air("ecmwf", IFS)}
    with_day = lambda d, x: d[pd.MultiIndex.from_frame(d[snowfall.KEY]).isin(pd.MultiIndex.from_frame(x[snowfall.KEY]))]  # noqa: E731
    return {k: snowfall3.with_air(with_day(s[k], a[f]), a[f]) for k, f in (("full", "noaa"), ("noaa", "noaa"), ("ifs", "ifs"), ("ens", "ifs"))}


def _kept(job):
    """A finished job is kept on disk, so that a stopped run goes on where it was."""
    part, winters, draw, work, _ = job
    f = work / "jobs" / f"{part}_{draw}_{min(set(WINTERS) - winters)}.pkl"
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        pd.to_pickle(_fit(job), f)
    return pd.read_pickle(f)


def _fit(job):
    part, winters, draw, work, judged = job
    if part in BEFORE:
        columns, learn, read = snowfall2_run.recipes()[part]
        season = pd.read_pickle(work / "season.pkl")
        m = snowfall2.TwoSteps(columns, proto()).fit([season[k] for k in learn], pd.read_pickle(work / "record.pkl"), winters)
        return part, snowfall2.window_days(judged, season[read], m, part)
    columns, shape, learn, read = PARTS[part]
    t = pd.read_pickle(work / "tables3.pkl")
    m = snowfall3.SiteSteps(columns, shape, proto(), draw).fit([t[k] for k in learn], pd.read_pickle(work / "record.pkl"), winters)
    if judged is None:
        return part, m
    if set(judged.winter) & winters:
        raise ValueError("A scored winter must not train a model")
    return part, snowfall3.window_days(judged, t[read], m, part)


def join_days(per_part: dict[str, list[pd.DataFrame]], mixes: dict[str, tuple]) -> pd.DataFrame:
    """One row per window: the redraws and then the parts averaged as odds, day by day. Only windows that every part covers."""
    t = None
    for part, tries in per_part.items():
        keys = [*WINDOW, "date"]
        first = tries[0][keys].reset_index(drop=True)
        mean = lambda what: snowfall3.odds_mean([x[f"{part}_{what}"].to_numpy() for x in tries])  # noqa: B023, E731
        d = first.assign(**{f"{part}_fell": mean("fell"), f"{part}_lasted": mean("lasted")})
        t = d if t is None else t.merge(d, on=keys, validate="1:1")
    q = {n: snowfall3.odds_mean([t[f"{p}_fell"] for p in ps]) * np.mean([t[f"{p}_lasted"] for p in ps], axis=0) for n, ps in mixes.items()}
    g = t[WINDOW].assign(**{n: np.log1p(-np.clip(v, 0, 1 - 1e-9)) for n, v in q.items()}).groupby(WINDOW)
    whole = g.size().reset_index(name="held").pipe(lambda x: x.held == (x.closed - x.opened).dt.days).to_numpy()
    return (1 - np.exp(g.sum())).reset_index()[whole].assign(y=lambda x: x.fell, date=lambda x: x.closed).reset_index(drop=True)


def same_as_published(name: str, p: pd.DataFrame) -> None:
    """Version 2 and its rivals must come out exactly as in the blind test, or the inputs are not the ones they were judged on."""
    told = json.loads((DATA / "blind_test.json").read_text(encoding="utf-8"))["snowfall"].get(name)
    for ours, theirs in {"version2": blind.MODEL, "noaa_own": "noaa", **{n: n for n in (*RIVALS_NOW[1:], *RIVALS_V2)}}.items() if told else ():
        if not np.isclose(((p[ours] - p.y) ** 2).mean(), told["error"][theirs], rtol=1e-6):
            raise SystemExit(f"{name}: {ours} is not what the blind test published")


def as_judged(p: pd.DataFrame, rivals: list[str]) -> dict:
    return blind.judge(p.rename(columns={"version3": blind.MODEL}), rivals, proto()["uncertainty"])


def show(name: str, j: dict) -> None:
    said = j["said"][blind.MODEL] / j["seen"]
    print(f"\n{name}: {j['mornings']} windows, {j['snowy']} snowfalls on {j['snowy_days']} days, expected over seen {said:.2f}, called at 50% {j['calls'][blind.MODEL]}")
    for r, g in j["over"].items():
        better = sum(v["removed"][r] > 0 for v in j["by_winter"].values())
        lo, hi = g["removed_95pct"]
        print(f"  error {j['error'][blind.MODEL] * 1e5:7.1f} against {j['error'][r] * 1e5:7.1f} {r:18s} {g['removed']:+.1%} [{lo:+.1%}, {hi:+.1%}] winters {better}/{len(j['by_winter'])}")


def building(a) -> None:
    if not (a.work / "tables3.pkl").exists():
        pd.to_pickle(tables(a.work), a.work / "tables3.pkl")
    record = {"own_record": pd.read_pickle(a.work / "record.pkl"), "sentinel2": sentinel(pd.read_csv(DATA / "sentinel2.csv.gz"))}
    judged = pd.concat([w.assign(judge=k) for k, w in record.items()], ignore_index=True)
    folds = [set(WINTERS[k::8]) for k in range(8)]
    jobs = [(p, set(WINTERS) - f, d, a.work, judged[judged.winter.isin(f)].drop(columns="judge").drop_duplicates(WINDOW))
            for p in (*PARTS, *BEFORE) for d in (DRAWS if p in PARTS else (None,)) for f in folds if f & HAS[p]]
    with ProcessPoolExecutor(a.workers) as ex:
        got = list(ex.map(_kept, jobs))
    tries = lambda p: [pd.concat([g[1] for g, j in zip(got, jobs, strict=True) if j[0] == p and j[2] == d], ignore_index=True) for d in (DRAWS if p in PARTS else (None,))]  # noqa: E731
    per = {p: tries(p) for p in (*PARTS, *BEFORE)}
    pd.to_pickle(per, a.work / "building_days.pkl")
    rec: dict = {"schema": "maloti.snowfall3-building/1", "winters": list(WINTERS), "redraws": len(DRAWS), "judges": {}}
    keys = [*WINDOW, "date"]
    for k, w in record.items():
        mine = {p: [x.merge(w[WINDOW], on=WINDOW) for x in v] for p, v in per.items()}
        days = None
        for p in BEFORE:
            days = mine[p][0] if days is None else days.merge(mine[p][0], on=keys, validate="1:1")
        before = snowfall2.windows_from_days(days, {"version2": ["full", "taught"], **{n: [p] for p, n in BEFORE.items()}})
        both = join_days({p: mine[p] for p in PARTS}, MIXES).merge(before[[*WINDOW, "version2", *BEFORE.values()]], on=WINDOW, validate="1:1")
        rec["judges"][k] = as_judged(both, ["version2", *RIVALS_NOW, *RIVALS_V2, *RIVALS_V3])
        show(k, rec["judges"][k])
    BUILDING.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def sentinel(s: pd.DataFrame) -> pd.DataFrame:
    return snowfall.windows(snowfall.looks_sentinel(s), snowfall.SENTINEL_MAX_DAYS)


def teach(a) -> None:
    jobs = [(p, set(WINTERS), d, a.work, None) for p in PARTS for d in DRAWS]
    if not (a.work / "tables3.pkl").exists():
        pd.to_pickle(tables(a.work), a.work / "tables3.pkl")
    made: dict = {p: [] for p in PARTS}
    with ProcessPoolExecutor(a.workers) as ex:
        for p, m in ex.map(_fit, jobs):
            made[p].append(m)
    MODELS.mkdir(parents=True, exist_ok=True)
    with lzma.open(MODELS / "model.pkl.xz", "wb") as f:
        pickle.dump(made, f, protocol=5)
    about = {"schema": "maloti.snowfall3-model/1", "sha256": blind.sha256(MODELS / "model.pkl.xz"), "taught_on": f"{min(WINTERS)} to {max(WINTERS)} without 2020",
             "version3": list(VERSION3), "redraws": len(DRAWS)}
    (MODELS / "model.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")
    print(about, (MODELS / "model.pkl.xz").stat().st_size / 1e6, "MB")


def check(a) -> None:
    """The one look at 2025 and 2026."""
    if CHECK.exists() and not a.again:
        raise SystemExit("The check has been run. It is run once; --again repeats the same numbers without writing.")
    about = json.loads((MODELS / "model.json").read_text(encoding="utf-8"))
    if blind.sha256(MODELS / "model.pkl.xz") != about["sha256"]:
        raise SystemExit("The model file is not the one on record")
    with lzma.open(MODELS / "model.pkl.xz", "rb") as f:
        made = pickle.load(f)
    p, sites = proto(), pd.read_csv(DATA / "sites.csv")
    got = {n: pd.read_csv(HELD / f"{n}.csv.gz") for n in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "sentinel2", "landsat")}
    g = {s: ground(n) for s, n in GROUNDS.items()}
    weather = {w: mountain.season_features(HELD / f"gefs_{w}.npz", sites, g["noaa"]) for w in blind.WINTERS}
    ecmwf = {w: {s: aw.load(HELD / f"{f}_{w}.npz", test_winters=True) for s, f in (("ecmwf", "ifs"), ("ecmwf_ens", "ens"))} for w in blind.WINTERS}
    _, read = blind.chances(blind.load(), pd.concat(weather.values(), ignore_index=True), {k: got[k] for k in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua")}, sites, p)
    windows = {"own_record": snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS), "sentinel2": sentinel(got["sentinel2"]), "landsat": sentinel(got["landsat"])}

    taught, _ = live.load(ROOT / "models" / "live")
    old = pd.concat([blind.agencies(taught, weather[w], ecmwf[w], sites, g) for w in blind.WINTERS], ignore_index=True)
    a_noaa, a_ecmwf = air("noaa", blind.WINTERS, HELD), air("ecmwf", blind.WINTERS, HELD)
    plain = lambda s: pd.concat([snowfall2.ready(ecmwf_rival.features(ecmwf[w][s], g[s], sites)) for w in blind.WINTERS], ignore_index=True)  # noqa: E731
    t = {"full": snowfall3.with_air(pd.concat([snowfall2.ready(snowfall.daily(weather[w], sites)) for w in blind.WINTERS], ignore_index=True), a_noaa),
         "ifs": snowfall3.with_air(plain("ecmwf"), a_ecmwf), "ens": snowfall3.with_air(plain("ecmwf_ens"), a_ecmwf)}

    rec: dict = {"schema": "maloti.snowfall3-check/1", "model": about["sha256"], "winters": list(blind.WINTERS), "judges": {}}
    kept = {}
    for name, w in windows.items():
        w = w[w.winter.isin(blind.WINTERS)].reset_index(drop=True)
        new = join_days({q: [snowfall3.window_days(w, t[PARTS[q][3]], m, q) for m in made[q]] for q in PARTS}, MIXES)
        before = live.snowfall_windows(w, old, taught.second_step()).rename(columns={"maloti": "version2", "noaa": "noaa_own"})
        both = new.merge(before[[*WINDOW, "version2", *RIVALS_NOW, *RIVALS_V2]], on=WINDOW, validate="1:1")
        if len(both) != len(before):
            raise SystemExit(f"{name}: {len(before) - len(both)} windows went missing")
        same_as_published(name, both)
        kept[name] = both
        rec["judges"][name] = as_judged(both, ["version2", *RIVALS_NOW, *RIVALS_V2, *RIVALS_V3])
        show(name, rec["judges"][name])
    rec["claims"] = claims(rec["judges"])
    print(json.dumps(rec["claims"], indent=1))
    if a.work:
        pd.to_pickle(kept, a.work / "check_windows.pkl")
    if not a.again:
        CHECK.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


RIVALS_NOW = ["noaa_own", "ecmwf_own", "ecmwf_ens_own"]  # the forecasts as issued, at the real height, with a fitted model and the same "did it last" step
RIVALS_V2 = ["ecmwf_taught", "ecmwf_ens_taught"]  # ECMWF given version 2's method
RIVALS_V3 = ["ecmwf3", "ens3", "ecmwf3_both"]  # ECMWF given version 3's method


def claims(judges: dict) -> dict:
    two = [judges["own_record"], judges["sentinel2"]]
    clear = lambda names: all(j["over"][r]["removed_95pct"][0] > 0 for j in two for r in names)  # noqa: E731
    return {"strong_against_todays_forecasts": clear(RIVALS_NOW), "better_than_version2": all(j["over"]["version2"]["removed"] > 0 for j in two), "clearly_better_than_version2": clear(["version2"]),
            "beats_ecmwf_given_our_method": clear([*RIVALS_V2, *RIVALS_V3]), "level_in_range": all(0.8 <= j["said"][blind.MODEL] / j["seen"] <= 1.25 for j in two)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["building", "teach", "check"])
    ap.add_argument("--work", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    np.random.seed(0)
    {"building": building, "teach": teach, "check": check}[a.step](a)
    return 0


if __name__ == "__main__":
    sys.exit(main())
