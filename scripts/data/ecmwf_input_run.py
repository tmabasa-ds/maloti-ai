"""ECMWF's forecast beside our own, as docs/ECMWF_INPUT_1_DESIGN.md says. The choice is made and committed before the exam.

    python scripts/data/ecmwf_input_run.py tables --archive A --gefs-dir G --saved S --work W
    python scripts/data/ecmwf_input_run.py choose --archive A --gefs-dir G --saved S --work W
    python scripts/data/ecmwf_input_run.py exam   --archive A --gefs-dir G --saved S --work W

--archive holds ifs_YYYY.npz, --saved the project files round7/ and snowfall1/. `tables` prepares inputs and fits nothing.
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
from maloti import ecmwf_input as ec
from maloti import reported, round3, round7, snowfall
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import Data, read_all  # noqa: E402

CHOICE, RESULT = DATA / "ecmwf_input1_choice.json", DATA / "ecmwf_input1.json"
DESIGN, OURS, KEY = [2016, 2017, 2018, 2019], {"cover": "alike", "snowfall": "blend_days"}, ec.KEY


def ecmwf(a, winters) -> pd.DataFrame:
    ground = pd.read_csv(DATA / f"{json.loads((DATA / 'ai_weather1_grounds.json').read_text())['ifs']['ground']}_orography.csv", index_col=0).to_numpy()
    sites = pd.read_csv(DATA / "sites.csv")
    return pd.concat([ec.features(aw.load(a.archive / f"ifs_{y}.npz"), ground, sites) for y in winters], ignore_index=True)


def tables(a, proto) -> None:
    """The full input tables of both models, with ECMWF's columns beside them, blank where there is none."""
    data = Data(str(a.gefs_dir), proto, max(round7.EXAM))
    e = ecmwf(a, [*DESIGN, *round7.EXAM])
    columns = round7.CANDIDATES["alike"]
    for w in (None, 2017, 2018, 2019):
        t, read = data.table(w, columns)
        t.merge(e, on=KEY, how="left", validate="1:1").to_pickle(a.work / f"cover_{w}.pkl")
        snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS).to_pickle(a.work / f"record_{w}.pkl")
    snowfall.daily(data.weather, data.sites).merge(e, on=KEY, how="left", validate="1:1").to_pickle(a.work / "daily.pkl")
    e.to_pickle(a.work / "ecmwf.pkl")


def record_of(a, w: int) -> pd.DataFrame:
    """Windows for a scored winter, read by a reader that never saw it."""
    r = pd.read_pickle(a.work / f"record_{w if w in (2017, 2018, 2019) else None}.pkl")
    return r[r.winter == w]


def _inside(job) -> pd.DataFrame:
    """Our own model with ECMWF's columns among its inputs, trained on every winter to 2019 but the one scored."""
    work, target, scored, proto = job
    w = scored[0] if scored[0] in (2017, 2018, 2019) else None
    extra = ec.inputs(target)
    if target == "cover":
        t = pd.read_pickle(work / f"cover_{w}.pkl")
        columns = [*round7.CANDIDATES["alike"], *extra]
        fit, at = t[(t.winter < ec.LAST_TAUGHT) & ~t.winter.isin(scored) & t.y.notna()], t[t.winter.isin(scored)]
        ec.guard(set(fit.winter), set(scored))
        return at[KEY].assign(inside=round7.build("alike", proto).fit(fit[columns], fit.y.astype(int)).predict_proba(at[columns])[:, 1])
    d, record = pd.read_pickle(work / "daily.pkl"), pd.read_pickle(work / f"record_{w}.pkl")
    train, at = record[(record.winter < ec.LAST_TAUGHT) & ~record.winter.isin(scored)], np.flatnonzero(d.winter.isin(scored))
    ec.guard(set(train.winter), set(scored))
    base = snowfall.CANDIDATES["blend_days"]
    p = (snowfall.chances(d, train, base, ("linear",), proto, at) + snowfall.chances(d, train, [*base, *extra], ("trees",), proto, at)) / 2
    return d.iloc[at][KEY].assign(inside=p)


def inside(a, proto, jobs: list) -> dict:
    out: dict = {}
    with ProcessPoolExecutor(a.workers) as ex:
        for (target, _), p in zip(jobs, ex.map(_inside, [(a.work, t, s, proto) for t, s in jobs]), strict=True):
            out.setdefault(target, []).append(p)
            print("inside", target, len(p), flush=True)
    return {t: pd.concat(v, ignore_index=True) for t, v in out.items()}


def base(a, target: str) -> pd.DataFrame:
    """Our own chances, each for a winter our model did not see, with ECMWF's inputs. `y` is there for snow on the ground."""
    if target == "cover":
        p = pd.concat([pd.read_pickle(a.saved / "round7" / f"{n}.pkl") for n in ("choice", "exam")], ignore_index=True)[[*KEY, "y", OURS[target]]]
    else:
        p = pd.read_pickle(a.saved / "snowfall1" / "days.pkl")[[*KEY, OURS[target]]]
    p = p.rename(columns={OURS[target]: "ours"}).assign(winter=lambda x: x.date.dt.year, ours_odds=lambda x: ec.odds(x.ours))
    return p[p.winter.isin([*DESIGN, *round7.EXAM])].merge(pd.read_pickle(a.work / "ecmwf.pkl"), on=KEY, how="left", validate="1:1").sort_values(KEY, ignore_index=True)


def stacks(a, proto, target: str, d: pd.DataFrame, folds: list[tuple[list[int], list[int]]]) -> pd.DataFrame:
    held = d[d.ec_snow_log.notna()].reset_index()
    record = pd.concat([record_of(a, w) for w in DESIGN], ignore_index=True)
    out = d.copy()
    for name, columns in ec.STACKS[target].items():
        new = []
        for train, scored in folds:
            p = ec.stack_cover(held, columns, train, scored, proto) if target == "cover" else ec.stack_snowfall(held, record, columns, train, scored, proto)
            new.append(pd.Series(p.to_numpy(), index=held["index"][p.index]))
        out[name] = ec.in_use(d, pd.concat(new))
    return out


def add_inside(p: pd.DataFrame, chances: pd.DataFrame) -> pd.DataFrame:
    p = p.merge(chances, on=KEY, how="left", validate="1:1")
    p["inside"] = p.inside.where(p.ec_snow_log.notna(), p.ours)
    return p


def scored_rows(p: pd.DataFrame, target: str, record: pd.DataFrame, models: list[str]) -> pd.DataFrame:
    if target == "cover":
        return p[p.y.notna()].astype({"y": int}).reset_index(drop=True)
    return snowfall.score_windows(record, p, p[models])


def choose(a, proto) -> None:
    rec = {"schema": "maloti.ecmwf-input1-choice/1", "winters": DESIGN}
    new = inside(a, proto, [(t, [w]) for t in OURS for w in DESIGN])
    folds = [([x for x in DESIGN if x != w], [w]) for w in DESIGN]
    models = ["ours", "recal", "few", "more", "inside"]
    for target in OURS:
        d = base(a, target)
        p = add_inside(stacks(a, proto, target, d[d.winter.isin(DESIGN)].reset_index(drop=True), folds), new[target])
        s = scored_rows(p, target, pd.concat([record_of(a, w) for w in DESIGN], ignore_index=True), models)
        error = {m: float(((s[m] - s.y) ** 2).mean()) for m in models}
        best = min(("few", "more", "inside"), key=error.get)
        rec[target] = {"n": len(s), "snow": int(s.y.sum()), "error": error, "less_error": {m: 1 - error[m] / error["ours"] for m in models[1:]},
                       "by_winter": {int(w): {m: float(1 - ((g[m] - g.y) ** 2).sum() / ((g.ours - g.y) ** 2).sum()) for m in models[1:]} for w, g in s.groupby("winter")},
                       "chosen": best if error[best] < error["ours"] else None}
    CHOICE.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def storms(p: pd.DataFrame, new: str) -> dict:
    """Reported storms since 2016: share in each forecast's own highest days of these winters."""
    rows = pd.read_csv(ROOT / "data" / "events" / "snowfall_dates.csv", parse_dates=["first", "last"])
    rows = rows[(rows.kind != "satellite") & (rows["first"].dt.year >= ec.FIRST)].reset_index(drop=True)
    storm = reported.storms(rows)
    b = reported.best(rows, storm, reported.areas(rows, p, pd.read_csv(DATA / "sites.csv"), ["ours", new]), ["ours", new])
    pick, out = np.random.default_rng(42).integers(len(b), size=(2000, len(b))), {"storms": len(b)}
    for c in (0.05, 0.10):
        hit = {m: (b[m] > 1 - c).to_numpy(float) for m in ("ours", new)}
        d = hit[new] - hit["ours"]
        out[f"top_{c:.0%}"] = {"ours": float(hit["ours"].mean()), "new": float(hit[new].mean()), "difference_95pct": [float(v) for v in np.quantile(d[pick].mean(axis=1), [0.025, 0.975])]}
    return out


def exam(a, proto) -> None:
    choice, exam_winters = json.loads(CHOICE.read_text(encoding="utf-8")), list(round7.EXAM)
    chosen = {t: choice[t]["chosen"] for t in OURS if choice[t]["chosen"]}
    new = inside(a, proto, [(t, exam_winters) for t, c in chosen.items() if c == "inside"])
    rec = {"schema": "maloti.ecmwf-input1/1", "chosen": {t: choice[t]["chosen"] for t in OURS}, "trained_to": 2019, "exam": exam_winters}
    s2 = read_all(("sentinel2",))
    for target, best in chosen.items():
        d = base(a, target)
        p = exam_stack(a, proto, target, d)
        if best == "inside":
            p = add_inside(p, new[target])
        pairs, models = [(best, "ours"), (best, "recal")], ["ours", "recal", best]
        judged = {}
        if target == "cover":
            judged["own_record"] = scored_rows(p, target, None, models)
            judged["sentinel2"] = round3.referee(p, s2)
            judged["landsat"] = round3.referee(p, read_all(("landsat_exam",)))
        else:
            judged["own_record"] = scored_rows(p, target, pd.concat([record_of(a, w) for w in exam_winters]), models)
            w = snowfall.windows(snowfall.looks_sentinel(s2), snowfall.SENTINEL_MAX_DAYS)
            judged["sentinel2"] = scored_rows(p, target, w[w.winter.isin(exam_winters)], models)
        rec[target] = {k: aw.report(v, pairs, proto, ranks=False) for k, v in judged.items()}
        rec[target]["helps"] = all(rec[target][k]["gain"][0]["clear"] for k in ("own_record", "sentinel2"))
        if target == "snowfall":
            folds = [([x for x in DESIGN if x != w], [w]) for w in DESIGN]
            past = stacks(a, proto, target, d[d.winter.isin(DESIGN)].reset_index(drop=True), folds)
            if best == "inside":
                past = add_inside(past, inside(a, proto, [(target, [w]) for w in DESIGN])[target])
            rec["reported_storms"] = storms(pd.concat([past, p], ignore_index=True), best)
        p[[*KEY, "ours", "recal", best]].to_pickle(a.work / f"exam_{target}.pkl")
    RESULT.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    for t in chosen:
        for k, j in rec[t].items():
            if k == "helps":
                print(t, "HELPS" if j else "NOT SHOWN")
                continue
            print(f"\n{t} {k}: {j['n']} cases, {j['snow']} snowy, expected", {m: round(v) for m, v in j["expected"].items()}, "error", {m: round(v, 5) for m, v in j["error"].items()})
            for g in j["gain"]:
                print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} winters {np.round(g['skill_95pct'], 3)} "
                      f"weeks {np.round(g['skill_95pct_weeks'], 3)} {g['winters_better']}/{g['winters']} {'CLEAR' if g['clear'] else ''}")
    print(rec.get("reported_storms"))


def exam_stack(a, proto, target: str, d: pd.DataFrame) -> pd.DataFrame:
    """Curves fitted on all of 2016 to 2019, chances for the exam winters."""
    p = stacks(a, proto, target, d, [(DESIGN, list(round7.EXAM))])
    return p[p.winter.isin(round7.EXAM)].reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["tables", "choose", "exam"])
    for n in ("archive", "gefs-dir", "saved", "work"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    {"tables": tables, "choose": choose, "exam": exam}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
