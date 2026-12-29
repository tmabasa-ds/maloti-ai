"""Our models against WeatherNext 2, GenCast's successor, in winter 2022, as docs/GENCAST_1_DESIGN.md says.

    python -m maloti.providers.weathernext A/fgn_2022.npz
    python scripts/data/gencast_run.py teach --archive A --era-dir E --gefs-tables T --work W
    python scripts/data/gencast_run.py score --saved S --work W

A holds ifs_, ens_ and fgn_YYYY.npz, E era5_YYYY.npz, T cover_None.pkl of ecmwf_input_run.py, W season.pkl, record.pkl and used.pkl of snowfall2_run.py,
S the project files (hostile-review/exam_review.pkl and ai-forecasts/ecmwf_rival_cover.pkl).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from maloti import ai_weather as aw
from maloti import ecmwf_rival as er
from maloti import review, round3, round7, snowfall, snowfall2
from maloti.protocol import load_protocol
from maloti.providers import ai_weather as archive
from maloti.providers import era5
from maloti.schemas import ContractError

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import read_all  # noqa: E402

KEY, RESULT, YEAR = er.KEY, DATA / "gencast1.json", 2022
BLOCK, GAP = 10, 7
COVER = [f"{r}_{f}" for r in ("ecmwf_taught", "era5_taught", "own_days") for f in ("trees", "blend")]
SNOWFALL = ["ecmwf_taught", "era5_taught", "ens_taught"]


def _ground(name: str) -> np.ndarray:
    return pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()


def _tables(a) -> None:
    """Site inputs of the rival (each member alone, and as an ensemble) and of the forecasts that teach it."""
    sites, g = pd.read_csv(DATA / "sites.csv"), json.loads((DATA / "ai_weather1_grounds.json").read_text())
    f, high = aw.load(a.archive / "fgn_2022.npz"), era5.ground()
    pd.to_pickle(high, a.work / "era5_ground.pkl")
    one = lambda m: {k: v if k == "runs" else v[:, [m]] for k, v in f.items()}  # noqa: E731
    out = {"fgn": er.features(f, high, sites), "members": [er.features(one(m), high, sites) for m in range(f["precip"].shape[1])]}
    for s in ("ifs", "ens"):
        out[s] = pd.concat([er.features(aw.load(a.archive / f"{s}_{y}.npz"), _ground(g[s]["ground"]), sites) for y in archive.SOURCES[s] if y != YEAR], ignore_index=True)
    out["era5"] = pd.concat([er.features(aw.load(a.era_dir / f"era5_{y}.npz"), high, sites) for y in era5.WINTERS if y != YEAR], ignore_index=True)
    pd.to_pickle(out, a.work / "rival_inputs.pkl")


def _models(fit: pd.DataFrame, cols: list[str], proto):
    y = fit.y.astype(int)
    line = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=proto["models"]["logistic"]["C"]))
    return round7.build("alike", proto).fit(fit[cols], y), line.fit(fit[cols], y)


def _chances(models, at: pd.DataFrame, cols: list[str]) -> np.ndarray:
    trees, line = (m.predict_proba(at[cols])[:, 1] for m in models)
    return np.column_stack([trees, (trees + line) / 2])


def _cover(job) -> tuple[str, str, pd.DataFrame]:
    name, a = job
    proto, t = load_protocol(ROOT / "protocol" / "protocol.json"), pd.read_pickle(a.work / "rival_inputs.pkl")
    y = pd.read_pickle(a.gefs_tables / "cover_None.pkl")[[*KEY, "y"]].dropna()
    judged = lambda d: d.merge(y, on=KEY, validate="1:1")  # noqa: E731
    at = t["fgn"].sort_values(KEY, ignore_index=True)
    if name != "own_days":
        cols, fit = er.columns("ifs"), judged(t["ifs" if name == "ecmwf_taught" else "era5"])
        if fit.winter.eq(YEAR).any() or fit.winter.max() >= 2025:
            raise ContractError("The scored or a sealed winter must not train")
        models = _models(fit, cols, proto)
        p = np.mean([_chances(models, m.sort_values(KEY), cols) for m in t["members"]], axis=0)
    else:
        cols, day, p = er.columns("ens"), (at.date - at.date.min()).dt.days, np.full((len(at), 2), np.nan)
        own = judged(at)
        when = (own.date - at.date.min()).dt.days
        for b in range(0, day.max() + 1, BLOCK):
            fit = pd.concat([judged(t["ens"]), own[(when < b - GAP) | (when >= b + BLOCK + GAP)]], ignore_index=True)
            here = ((day >= b) & (day < b + BLOCK)).to_numpy()
            p[here] = _chances(_models(fit, cols, proto), at[here], cols)
    return "cover", name, at[KEY].assign(**{f"{name}_trees": p[:, 0], f"{name}_blend": p[:, 1]})


def _snowfall(job) -> tuple[str, str, pd.DataFrame]:
    name, a = job
    proto, t = load_protocol(ROOT / "protocol" / "protocol.json"), pd.read_pickle(a.work / "rival_inputs.pkl")
    record = pd.read_pickle(a.work / "record.pkl")
    s2 = snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    w = pd.concat([x[x.winter == YEAR] for x in (record, s2)]).drop_duplicates(["site_id", "opened", "closed", "fell"])
    source, cols = {"ecmwf_taught": ("ifs", snowfall2.PLAIN), "era5_taught": ("era5", snowfall2.PLAIN), "ens_taught": ("ens", snowfall2.ENSEMBLE)}[name]
    learn = snowfall2.ready(t[source])
    winters = set(learn.winter) - {YEAR}
    if max(winters) >= 2025:
        raise ContractError("A sealed winter must not train")
    m = snowfall2.TwoSteps(cols, proto).fit([learn], record, winters)
    got = [snowfall2.window_days(w, snowfall2.ready(d), m, name) for d in (t["members"] if name != "ens_taught" else [t["fgn"]])]
    mean = {c: np.mean([g[c] for g in got], axis=0) for c in (f"{name}_fell", f"{name}_lasted")}
    return "snowfall", name, got[0].assign(**mean)


def teach(a) -> None:
    if not (a.work / "rival_inputs.pkl").exists():
        _tables(a)
    got = {}
    with ProcessPoolExecutor(a.workers) as ex:
        jobs = [ex.submit(_cover, (n, a)) for n in ("own_days", "era5_taught", "ecmwf_taught")] + [ex.submit(_snowfall, (n, a)) for n in SNOWFALL]
        for j in jobs:
            kind, name, d = j.result()
            on = KEY if kind == "cover" else ["site_id", "winter", "opened", "closed", "fell", "date"]
            got[kind] = d if kind not in got else got[kind].merge(d, on=on, validate="1:1")
            print(kind, name, flush=True)
    pd.to_pickle(got, a.work / "rival_chances.pkl")


def compare(p: pd.DataFrame, model: str, against: str, draws: int, seed: int) -> dict:
    """Share of the rival's Brier error that `model` removes, whole weeks drawn, and without the week that helped `model` most."""
    week = (p.date - pd.Timestamp(f"{YEAR}-05-01")).dt.days // 7
    e = pd.DataFrame({"a": (p[against] - p.y) ** 2, "m": (p[model] - p.y) ** 2}).groupby(week).sum()
    v = e.to_numpy()
    s = v[np.random.default_rng(seed).integers(len(v), size=(draws, len(v)))].sum(axis=1)
    rest = e.drop((e.a - e.m).idxmax()).sum()
    return {"model": model, "against": against, "skill": float(1 - e.m.sum() / e.a.sum()), "skill_95pct_weeks": [float(x) for x in np.quantile(1 - s[:, 1] / s[:, 0], [0.025, 0.975])],
            "weeks_better": int((e.m < e.a).sum()), "weeks": len(e), "without_best_week": float(1 - rest.m / rest.a)}


def judge(p: pd.DataFrame, ours: str, rivals: list[str], others: list[str], u: dict) -> dict:
    p = p.dropna(subset=[ours, *rivals, *others]).astype({"y": int}).reset_index(drop=True)
    error = {m: float(((p[m] - p.y) ** 2).mean()) for m in (ours, *rivals, *others)}
    best, cmp = min(rivals, key=error.get), lambda m, r: compare(p, m, r, u["bootstrap_draws"], u["seed"])
    return {"n": len(p), "snow": int(p.y.sum()), "snow_dates": int(p[p.y == 1].date.nunique()), "error": error, "expected": {m: float(p[m].sum()) for m in error}, "best_rival": best,
            "ours_over": {r: cmp(ours, r) for r in rivals}, "best_rival_over": {o: cmp(best, o) for o in others}, "ours_over_others": {o: cmp(ours, o) for o in others}}


def score(a) -> None:
    u, got = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"], pd.read_pickle(a.work / "rival_chances.pkl")
    rec: dict = {"schema": "maloti.gencast/1", "winter": YEAR, "rival": "WeatherNext 2 (FGN), 32 members"}
    ecmwf = ["ifs_past", "ifs_most", "ens_most"]
    p = pd.read_pickle(a.saved / "hostile-review" / "exam_review.pkl").rename(columns={"alike": "ours"})[[*KEY, "winter", "y", "ours", review.TERRAIN_RIVAL]]
    e = pd.read_pickle(a.saved / "ai-forecasts" / "ecmwf_rival_cover.pkl")[[*KEY, *(f"{n}_{f}" for n in ecmwf for f in ("trees", "blend"))]]
    p = p[p.winter == YEAR].merge(e, on=KEY, validate="1:1").merge(got["cover"], on=KEY, validate="1:1")
    others = [review.TERRAIN_RIVAL, "ifs_most_blend", "ens_most_blend"]
    judges = {"sentinel2": round3.referee(p, read_all(("sentinel2",))), "own_record": p[p.y.notna()], "landsat": round3.referee(p, read_all(("landsat_exam",)))}
    rec["cover"] = {k: judge(q, "ours", COVER, others, u) for k, q in judges.items()}

    t = pd.read_pickle(a.work / "used.pkl")[0]
    f = got["snowfall"].rename(columns={f"{r}_{c}": f"fgn_{r}_{c}" for r in SNOWFALL for c in ("fell", "lasted")})  # the older ECMWF rivals share some names
    t = t[t.winter == YEAR].merge(f, on=["site_id", "winter", "opened", "closed", "fell", "date"], validate="1:1")
    mixes = {"ours": ["full", "taught"], "noaa": ["full"], "ifs_taught": ["ifs_taught"], "ens_own": ["ens_own"], **{f"fgn_{r}": [f"fgn_{r}"] for r in SNOWFALL}}
    w = snowfall2.windows_from_days(t, mixes)
    s2 = snowfall.windows(snowfall.looks_sentinel(read_all(("sentinel2",))), snowfall.SENTINEL_MAX_DAYS)
    on = ["site_id", "opened", "closed", "fell"]
    rec["snowfall"] = {k: judge(w.merge(v[v.winter == YEAR][on], on=on), "ours", [f"fgn_{r}" for r in SNOWFALL], ["noaa", "ifs_taught", "ens_own"], u)
                       for k, v in {"sentinel2": s2, "own_record": pd.read_pickle(a.work / "record.pkl")}.items()}
    line = lambda g: f"{g['skill']:+.3f} {np.round(g['skill_95pct_weeks'], 3)} weeks {g['weeks_better']}/{g['weeks']} without best week {g['without_best_week']:+.3f}"  # noqa: E731
    for kind in ("cover", "snowfall"):
        rec[kind]["ahead_in_2022"] = all(j["ours_over"][j["best_rival"]]["skill_95pct_weeks"][0] > 0 for j in (rec[kind]["sentinel2"], rec[kind]["own_record"]))
        for k, j in rec[kind].items():
            if k == "ahead_in_2022":
                continue
            print(f"\n{kind} {k}: {j['n']} cases, {j['snow']} snowy on {j['snow_dates']} days")
            print("  error", {m: round(v, 5) for m, v in j["error"].items()}, "\n  expected", {m: round(v) for m, v in j["expected"].items()})
            for title in ("ours_over", "best_rival_over", "ours_over_others"):
                for r, g in j[title].items():
                    print(" ", title, r, line(g), "<- best rival" if title == "ours_over" and r == j["best_rival"] else "")
        print(kind, "AHEAD IN 2022" if rec[kind]["ahead_in_2022"] else "NOT CLEARLY AHEAD")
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
