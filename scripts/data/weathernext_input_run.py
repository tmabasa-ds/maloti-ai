"""WeatherNext 2 inside our models, as docs/WEATHERNEXT_INPUT_DESIGN.md says.

    python scripts/data/weathernext_input_run.py teach --archive A --era-dir E --gefs-tables T --work W
    python scripts/data/weathernext_input_run.py score --saved S --gefs-tables T --work W

Folders as in gencast2_run.py.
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
from maloti import gencast, round3, round7, snowfall, snowfall2
from maloti.protocol import load_protocol
from maloti.providers import era5
from maloti.schemas import ContractError

sys.path.insert(0, str(Path(__file__).parent))
from gencast2_run import _site  # noqa: E402
from gencast_run import _ground  # noqa: E402
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import read_all  # noqa: E402

KEY, RESULT = er.KEY, DATA / "weathernext_input.json"
WINTERS, READ = (2022, 2023, 2024), {"google": "fgn", "ecmwf": "ifs"}
OURS = round7.CANDIDATES["alike"]
NEW = [f"new_{c}" for c in er.PLAIN]
KEPT = [c for c in OURS if not c.startswith("site_") and c != "gefs_swe_log"]
INPUTS = {"swap": KEPT + NEW, "join": OURS + NEW}
WINDOW = ["site_id", "winter", "opened", "closed", "fell", "date"]


def _taught(a) -> pd.DataFrame:
    high = pd.read_pickle(a.work / "era5_ground.pkl")
    d = pd.concat([_site(aw.load(a.era_dir / f"era5_{y}.npz"), high) for y in era5.WINTERS if y < round7.LAST_TAUGHT], ignore_index=True)
    if d.winter.max() >= min(round7.EXAM):
        raise ContractError("Only 2000 to 2019 may teach")
    return d


def _read(a, source: str) -> list[pd.DataFrame]:
    """One table per member, all three winters."""
    ground = pd.read_pickle(a.work / "era5_ground.pkl") if source == "fgn" else _ground(json.loads((DATA / "ai_weather1_grounds.json").read_text())[source]["ground"])
    got = [aw.load(a.archive / f"{source}_{y}.npz") for y in WINTERS]
    return [pd.concat([_site({k: v if k == "runs" else v[:, [m]] for k, v in f.items()}, ground) for f in got], ignore_index=True) for m in range(got[0]["precip"].shape[1])]


def _named(d: pd.DataFrame) -> pd.DataFrame:
    return d[[*KEY, *er.PLAIN]].rename(columns={c: f"new_{c}" for c in er.PLAIN})


def _cover(job) -> tuple[str, str, pd.DataFrame]:
    form, a = job
    proto, t, cols = load_protocol(ROOT / "protocol" / "protocol.json"), pd.read_pickle(a.gefs_tables / "cover_None.pkl"), INPUTS[form]
    fit = t[(t.winter < round7.LAST_TAUGHT) & t.y.notna()].merge(_named(_taught(a)), on=KEY, validate="1:1")
    model, at, out = round7.build("alike", proto).fit(fit[cols], fit.y.astype(int)), t[t.winter.isin(WINTERS)], None
    for name, source in READ.items():
        tables = [at.merge(_named(d), on=KEY, validate="1:1") for d in _read(a, source)]
        p = np.mean([model.predict_proba(x[cols])[:, 1] for x in tables], axis=0)
        d = tables[0][KEY].assign(**{f"{form}_{name}": p})
        out = d if out is None else out.merge(d, on=KEY, how="outer", validate="1:1")
    return "cover", form, out


def _snowfall(job) -> tuple[str, str, pd.DataFrame]:
    _, a = job
    proto, record = load_protocol(ROOT / "protocol" / "protocol.json"), pd.read_pickle(a.work / "record.pkl")
    s2 = snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    w = pd.concat([x[x.winter.isin(WINTERS)] for x in (record, s2)]).drop_duplicates(["site_id", "opened", "closed", "fell"])
    learn, out = snowfall2.ready(_taught(a)), None
    m = snowfall2.TwoSteps(snowfall2.PLAIN, proto).fit([learn], record, set(learn.winter))
    for name, source in READ.items():
        got = [snowfall2.window_days(w, snowfall2.ready(d), m, f"part_{name}") for d in _read(a, source)]
        d = got[0].assign(**{c: np.mean([g[c] for g in got], axis=0) for c in (f"part_{name}_fell", f"part_{name}_lasted")})
        out = d if out is None else out.merge(d, on=WINDOW, how="outer", validate="1:1")
    return "snowfall", "", out


def _run(job):
    return (_snowfall if job[0] == "snowfall" else _cover)(job)


def teach(a) -> None:
    got: dict = {"cover": None}
    with ProcessPoolExecutor(a.workers) as ex:
        for kind, form, d in ex.map(_run, [(f, a) for f in ("swap", "join", "snowfall")]):
            got[kind] = d if got.get(kind) is None else got[kind].merge(d, on=KEY, validate="1:1")
            print(kind, form, flush=True)
    pd.to_pickle(got, a.work / "weathernext_input.pkl")


def judge(p: pd.DataFrame, models: list[str], pairs: list[tuple[str, str]], u: dict) -> dict:
    p = p.dropna(subset=models).astype({"y": int}).reset_index(drop=True)
    snow = int(p.y.sum())
    return {"n": len(p), "snow": snow, "snow_dates": int(p[p.y == 1].date.nunique()),
            "error": {m: float(((p[m] - p.y) ** 2).mean()) for m in models}, "level": {m: float(p[m].sum() / snow) for m in models},
            "pairs": [gencast.compare(p, m, r, u["bootstrap_draws"], u["seed"]) for m, r in pairs]}


def verdict(judges: dict) -> dict:
    """The three conditions, on Sentinel-2 and our own record."""
    both = [judges[k] for k in ("sentinel2", "own_record")]
    first = [next(g for g in j["pairs"] if (g["model"], g["against"]) == ("google", "ours")) for j in both]
    level = lambda j: 0.8 <= j["level"]["google"] <= 1.25 or abs(np.log(j["level"]["google"])) < abs(np.log(j["level"]["ours"]))  # noqa: E731
    c = {"less_error": all(g["skill_95pct"][0] > 0 for g in first), "two_of_three_winters": all(g["winters_better"] >= 2 for g in first), "level": all(bool(level(j)) for j in both)}
    return {**c, "helps": all(c.values())}


def score(a) -> None:
    u, got = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"], pd.read_pickle(a.work / "weathernext_input.pkl")
    rec: dict = {"schema": "maloti.weathernext-input/1", "winters": list(WINTERS)}
    p = pd.read_pickle(a.saved / "hostile-review" / "exam_review.pkl").rename(columns={"alike": "ours"})[[*KEY, "winter", "y", "ours"]].merge(got["cover"], on=KEY, validate="1:1")
    p = p.assign(google=(p.ours + p.swap_google) / 2, ecmwf=(p.ours + p.swap_ecmwf) / 2)
    cover = {"sentinel2": round3.referee(p, read_all(("sentinel2",))), "own_record": p[p.y.notna()], "landsat": round3.referee(p, read_all(("landsat_exam",)))}
    t = pd.read_pickle(a.work / "used.pkl")[0].merge(got["snowfall"], on=WINDOW, validate="1:1")
    w = snowfall2.windows_from_days(t, {"ours": ["full", "taught"], "google": ["full", "taught", "part_google"], "ecmwf": ["full", "taught", "part_ecmwf"],
                                        "part_google": ["part_google"], "part_ecmwf": ["part_ecmwf"]})
    on, s2 = ["site_id", "opened", "closed", "fell"], snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    fresh = {k: w.merge(v[v.winter.isin(WINTERS)][on], on=on) for k, v in {"sentinel2": s2, "own_record": pd.read_pickle(a.work / "record.pkl")}.items()}
    main_pairs = [("google", "ours"), ("google", "ecmwf"), ("ecmwf", "ours")]
    more = {"cover": [("swap_google", "ours"), ("join_google", "ours"), ("swap_google", "swap_ecmwf"), ("join_google", "join_ecmwf")], "snowfall": [("part_google", "part_ecmwf")]}
    for target, tables in (("cover", cover), ("snowfall", fresh)):
        pairs = main_pairs + more[target]
        models = list(dict.fromkeys(m for q in pairs for m in q))
        judges = {k: judge(q, models, pairs, u) for k, q in tables.items()}
        rec[target] = {**judges, "verdict": verdict(judges)}
        for k, j in judges.items():
            print(f"\n{target} {k}: {j['n']} cases, {j['snow']} snowy on {j['snow_dates']} days")
            print("  error", {m: round(v, 5) for m, v in j["error"].items()}, "\n  level", {m: round(v, 2) for m, v in j["level"].items()})
            for g in j["pairs"]:
                by = {y: round(v, 3) for y, v in g["by_winter"].items()}
                print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} {np.round(g['skill_95pct'], 3)} {g['winters_better']}/{g['winters']} less best week {g['without_best_week']:+.3f} {by}")
        print(target, rec[target]["verdict"])
    RESULT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["teach", "score"])
    for n in ("archive", "era-dir", "gefs-tables", "saved"):
        ap.add_argument(f"--{n}", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    {"teach": teach, "score": score}[a.step](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
