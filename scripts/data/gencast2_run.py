"""Our models against GenCast and WeatherNext 2, as docs/GENCAST_2_DESIGN.md says.

    python scripts/data/gencast2_run.py teach --archive A --era-dir E --gefs-tables T --work W   # can be stopped and started again
    python scripts/data/gencast2_run.py score --saved S --work W

A holds fgn_YYYY.npz, gencast_YYYY_00.npz and gencast_YYYY_06.npz besides ifs_ and ens_YYYY.npz. The rest is as in gencast_run.py.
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
from maloti import ecmwf_rival as er
from maloti import gencast, review, round3, round7, snowfall, snowfall2
from maloti.protocol import load_protocol
from maloti.providers import ai_weather as archive
from maloti.providers import era5
from maloti.schemas import ContractError

sys.path.insert(0, str(Path(__file__).parent))
from gencast_run import _chances, _ground, _models  # noqa: E402
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import read_all  # noqa: E402

KEY, RESULT = er.KEY, DATA / "gencast2.json"
WINTERS = {"fgn": (2022, 2023, 2024), "gencast_00": (2021, 2022, 2023, 2024), "gencast_06": (2021, 2022, 2023, 2024)}
RECIPES, DECIDE = ("era5_taught", "ecmwf_taught", "own_winters"), (2022, 2023, 2024)
WINDOW = ["site_id", "winter", "opened", "closed", "fell", "date"]


def _file(a, kind: str, year: int) -> Path:
    return a.archive / (f"fgn_{year}.npz" if kind == "fgn" else f"gencast_{year}_{kind[-2:]}.npz")


def _site(f: dict, ground: np.ndarray) -> pd.DataFrame:
    return er.features(f, ground, pd.read_csv(DATA / "sites.csv"))


def teacher(a, source: str, kind: str, without: int) -> pd.DataFrame:
    """Inputs of a teaching forecast, as coarse as the rival, in every winter but the one scored."""
    if source == "era5":
        years, ground, path = era5.WINTERS, pd.read_pickle(a.work / "era5_ground.pkl"), lambda y: a.era_dir / f"era5_{y}.npz"
    elif source in WINTERS:
        return pd.concat([_site(gencast.rival(aw.load(_file(a, source, y)), source), pd.read_pickle(a.work / "era5_ground.pkl")) for y in WINTERS[source] if y != without], ignore_index=True)
    else:
        g = json.loads((DATA / "ai_weather1_grounds.json").read_text())
        years, ground, path = archive.SOURCES[source], _ground(g[source]["ground"]), lambda y: a.archive / f"{source}_{y}.npz"
    return pd.concat([_site(gencast.thin(aw.load(path(y)), kind), ground) for y in years if y != without], ignore_index=True)


def _job(job) -> str:
    kind, winter, recipe, a = job
    out = a.work / "gencast2" / f"{kind}_{winter}_{recipe}.pkl"
    if out.exists():
        return out.name
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    sources = {"era5_taught": ["era5"], "ecmwf_taught": ["ifs"], "own_winters": ["ens", kind]}[recipe]
    learn = [teacher(a, s, kind, winter) for s in sources]
    if any((d.winter == winter).any() or d.winter.max() >= 2025 for d in learn):
        raise ContractError("The scored or a sealed winter must not train")
    f, ground = gencast.rival(aw.load(_file(a, kind, winter)), kind), pd.read_pickle(a.work / "era5_ground.pkl")
    alone = recipe != "own_winters"
    read = [_site({k: v if k == "runs" else v[:, [m]] for k, v in f.items()}, ground) for m in range(f["precip"].shape[1])] if alone else [_site(f, ground)]
    read = [d.sort_values(KEY, ignore_index=True) for d in read]
    cols, y = er.columns("ifs" if alone else "ens"), pd.read_pickle(a.gefs_tables / "cover_None.pkl")[[*KEY, "y"]].dropna()
    models = _models(pd.concat([d.merge(y, on=KEY, validate="1:1") for d in learn], ignore_index=True), cols, proto)
    p = np.mean([_chances(models, d, cols) for d in read], axis=0)
    cover = read[0][KEY].assign(**{f"{kind}_{recipe}_trees": p[:, 0], f"{kind}_{recipe}_blend": p[:, 1]})

    record = pd.read_pickle(a.work / "record.pkl")
    s2 = snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    w = pd.concat([x[x.winter == winter] for x in (record, s2)]).drop_duplicates(["site_id", "opened", "closed", "fell"])
    learn = [snowfall2.ready(d) for d in learn]
    name = f"{kind}_{recipe}"
    m = snowfall2.TwoSteps(snowfall2.PLAIN if alone else snowfall2.ENSEMBLE, proto).fit(learn, record, set().union(*(set(d.winter) for d in learn)))
    got = [snowfall2.window_days(w, snowfall2.ready(d), m, name) for d in read]
    fresh = got[0].assign(**{c: np.mean([g[c] for g in got], axis=0) for c in (f"{name}_fell", f"{name}_lasted")})
    out.parent.mkdir(exist_ok=True)
    pd.to_pickle({"cover": cover, "snowfall": fresh}, out)
    return out.name


def teach(a) -> None:
    jobs = [(k, w, r, a) for k, ws in WINTERS.items() for w in ws for r in RECIPES if all(_file(a, k, y).exists() for y in ws)]
    with ProcessPoolExecutor(a.workers) as ex:
        for done in ex.map(_job, jobs):
            print(done, flush=True)


def held(a) -> list[str]:
    """Rivals taught for every one of their winters."""
    return [k for k, ws in WINTERS.items() if all((a.work / "gencast2" / f"{k}_{w}_{r}.pkl").exists() for w in ws for r in RECIPES)]


def _all(a, what: str, on: list[str]) -> pd.DataFrame:
    out = None
    for kind, winters in WINTERS.items():
        for r in RECIPES if kind in held(a) else ():
            d = pd.concat([pd.read_pickle(a.work / "gencast2" / f"{kind}_{w}_{r}.pkl")[what] for w in winters], ignore_index=True)
            out = d if out is None else out.merge(d, on=on, how="outer", validate="1:1")
    return out


def judge(p: pd.DataFrame, rivals: list[str], others: list[str], u: dict) -> dict:
    p = p.dropna(subset=["ours", *rivals, *others]).astype({"y": int}).reset_index(drop=True)
    error = {m: float(((p[m] - p.y) ** 2).mean()) for m in ("ours", *rivals, *others)}
    best, cmp = min(rivals, key=error.get), lambda m, r: gencast.compare(p, m, r, u["bootstrap_draws"], u["seed"])
    return {"n": len(p), "snow": int(p.y.sum()), "snow_dates": int(p[p.y == 1].date.nunique()), "winters": sorted(int(w) for w in p.winter.unique()), "error": error,
            "expected": {m: float(p[m].sum()) for m in error}, "best_rival": best, "ours_over": {r: cmp("ours", r) for r in rivals}, "best_rival_over": {o: cmp(best, o) for o in others}}


def score(a) -> None:
    u, rec = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"], {"schema": "maloti.gencast2/1", "decide": list(DECIDE)}
    p = pd.read_pickle(a.saved / "hostile-review" / "exam_review.pkl").rename(columns={"alike": "ours"})[[*KEY, "winter", "y", "ours", review.TERRAIN_RIVAL]]
    p = p.merge(pd.read_pickle(a.saved / "ai-forecasts" / "ecmwf_rival_cover.pkl")[[*KEY, "ifs_most_blend"]], on=KEY, validate="1:1").merge(_all(a, "cover", KEY), on=KEY, how="left", validate="1:1")
    judges = {"sentinel2": round3.referee(p, read_all(("sentinel2",))), "own_record": p[p.y.notna()], "landsat": round3.referee(p, read_all(("landsat_exam",)))}
    t = pd.read_pickle(a.work / "used.pkl")[0].merge(_all(a, "snowfall", WINDOW), on=WINDOW, how="left", validate="1:1")
    names = [f"{k}_{r}" for k in held(a) for r in RECIPES]
    w = snowfall2.windows_from_days(t, {"ours": ["full", "taught"], "noaa": ["full"], "ifs_taught": ["ifs_taught"], **{n: [n] for n in names}})
    on, s2 = ["site_id", "opened", "closed", "fell"], snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    fresh = {k: w.merge(v[v.winter.isin(round7.EXAM)][on], on=on) for k, v in {"sentinel2": s2, "own_record": pd.read_pickle(a.work / "record.pkl")}.items()}
    for target, tables, forms, others in (("cover", judges, ("_trees", "_blend"), [review.TERRAIN_RIVAL, "ifs_most_blend"]), ("snowfall", fresh, ("",), ["noaa", "ifs_taught"])):
        for rival, kinds in (("gencast", ("gencast_00", "gencast_06")), ("weathernext2", ("fgn",))):
            rivals = [f"{k}_{r}{f}" for k in kinds if k in held(a) for r in RECIPES for f in forms]
            if not rivals:
                print(f"\n{target}: no {rival} files, not scored")
                continue
            for period, winters in (("decide", DECIDE), *((("2021", (2021,)),) if rival == "gencast" else ())):
                got = {k: judge(q[q.winter.isin(winters)], rivals, others, u) for k, q in tables.items()}
                clear = all(got[k]["ours_over"][got[k]["best_rival"]]["skill_95pct"][0] > 0 for k in ("sentinel2", "own_record"))
                rec.setdefault(target, {}).setdefault(rival, {})[period] = {**got, "beaten": clear}
                for k, j in got.items():
                    show = lambda g: f"{g['skill']:+.3f} {np.round(g['skill_95pct'], 3)} {g['winters_better']}/{g['winters']} less best week {g['without_best_week']:+.3f} { {w: round(v, 2) for w, v in g['by_winter'].items()} }"  # noqa: E731, E501
                    print(f"\n{target} vs {rival}, {period}, {k}: {j['n']} cases, {j['snow']} snowy on {j['snow_dates']} days")
                    print("  error", {m: round(v, 5) for m, v in j["error"].items()})
                    print("  expected", {m: round(v) for m, v in j["expected"].items()})
                    for title in ("ours_over", "best_rival_over"):
                        for r, g in j[title].items():
                            print(" ", title, r, show(g), "<- best" if title == "ours_over" and r == j["best_rival"] else "")
                print(target, rival, period, "CLEARLY AHEAD" if clear else "NOT CLEARLY AHEAD")
    RESULT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["teach", "score"])
    for n in ("archive", "era-dir", "gefs-tables", "saved"):
        ap.add_argument(f"--{n}", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    {"teach": teach, "score": score}[a.step](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
