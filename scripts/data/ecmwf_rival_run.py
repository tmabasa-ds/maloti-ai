"""Our models against ECMWF's forecast given the terrain, as docs/ECMWF_RIVAL_DESIGN.md says.

    python scripts/data/ecmwf_rival_run.py --archive A --gefs-tables W --saved S --out-dir O

--archive holds ifs_ and ens_YYYY.npz, --gefs-tables the --work folder of ecmwf_input_run.py, --saved the project files (hostile-review/, snowfall1/).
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
from maloti import review, round3, round7, snowfall
from maloti.protocol import load_protocol
from maloti.providers import ai_weather as archive

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import read_all  # noqa: E402

KEY, RESULT = er.KEY, DATA / "ecmwf_rival.json"
RIVALS = {"ifs_past": ("ifs", "past"), "ifs_most": ("ifs", "most"), "ens_most": ("ens", "most")}


def _fit(job):
    kind, name, a = job
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    record = pd.read_pickle(a.gefs_tables / "record_None.pkl")
    if name == "ours_same_winters":  # our snowfall recipe on NOAA, with only the winters ifs_past had
        d = pd.read_pickle(a.gefs_tables / "daily.pkl")
        at = np.flatnonzero(d.winter.isin(round7.EXAM))
        w = record[record.winter.isin([2016, 2017, 2018, 2019])]
        return kind, name, d.iloc[at][KEY].assign(blend=snowfall.chances(d, w, snowfall.CANDIDATES["blend_days"], ("linear", "trees"), proto, at))
    source, plan = RIVALS[name]
    ground = pd.read_csv(DATA / f"{json.loads((DATA / 'ai_weather1_grounds.json').read_text())[source]['ground']}_orography.csv", index_col=0).to_numpy()
    sites, winters = pd.read_csv(DATA / "sites.csv"), list(archive.SOURCES[source])
    d = pd.concat([er.features(aw.load(a.archive / f"{source}_{y}.npz"), ground, sites) for y in winters], ignore_index=True).sort_values(KEY, ignore_index=True)
    cols, folds = er.columns(source), er.folds(winters, plan)
    if kind == "snowfall":
        return kind, name, er.fresh(d, record, cols, folds, proto)
    y = pd.read_pickle(a.gefs_tables / "cover_None.pkl")[[*KEY, "y"]]
    return kind, name, er.cover(d.merge(y, on=KEY, how="left", validate="1:1"), cols, folds, proto)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("archive", "gefs-tables", "saved", "out-dir"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    u = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    base = {"cover": pd.read_pickle(a.saved / "hostile-review" / "exam_review.pkl").rename(columns={"alike": "ours"})[[*KEY, "winter", "y", "ours", review.TERRAIN_RIVAL]],
            "snowfall": pd.read_pickle(a.saved / "snowfall1" / "exam.pkl").rename(columns={"blend_days": "ours"})[[*KEY, "winter", "ours"]]}
    jobs = [(k, n, a) for k in base for n in RIVALS] + [("snowfall", "ours_same_winters", a)]
    with ProcessPoolExecutor(a.workers) as ex:
        for kind, name, p in ex.map(_fit, jobs):
            base[kind] = base[kind].merge(p.rename(columns={c: f"{name}_{c}" for c in ("trees", "blend") if c in p}), on=KEY, how="left", validate="1:1")
            print(kind, name, flush=True)
    record, s2 = pd.read_pickle(a.gefs_tables / "record_None.pkl"), read_all(("sentinel2",))
    rec: dict = {"schema": "maloti.ecmwf-rival/1", "exam": list(round7.EXAM)}
    for kind, p in base.items():
        rivals = [f"{n}_{f}" for n in RIVALS for f in ("trees", "blend")]
        others = [review.TERRAIN_RIVAL] if kind == "cover" else ["ours_same_winters_blend"]
        p = p.dropna(subset=rivals).sort_values(KEY, ignore_index=True)
        p.to_pickle(a.out_dir / f"ecmwf_rival_{kind}.pkl")
        if kind == "cover":
            judges = {"sentinel2": round3.referee(p, s2), "own_record": p[p.y.notna()].reset_index(drop=True), "landsat": round3.referee(p, read_all(("landsat_exam",)))}
        else:
            w = snowfall.windows(snowfall.looks_sentinel(s2), snowfall.SENTINEL_MAX_DAYS)
            judges = {k: snowfall.score_windows(v[v.winter.isin(round7.EXAM)], p, p[["ours", *others, *rivals]]) for k, v in {"sentinel2": w, "own_record": record}.items()}
        rec[kind] = {}
        for k, q in judges.items():
            q = q.astype({"y": int})
            error = {m: float(((q[m] - q.y) ** 2).mean()) for m in ("ours", *others, *rivals)}
            best = min(rivals, key=error.get)
            cmp = lambda m, r, q=q: review.compare(q, m, r, u["bootstrap_draws"], u["seed"])  # noqa: E731
            rec[kind][k] = {"n": len(q), "snow": int(q.y.sum()), "snow_dates": int(q[q.y == 1].date.nunique()), "error": error, "expected": {m: float(q[m].sum()) for m in error},
                            "best_rival": best, "ours_over": {r: cmp("ours", r) for r in rivals}, "noaa_with_terrain_over_best": cmp(others[0], best) if kind == "cover" else None,
                            "same_winters": cmp("ours_same_winters_blend", "ifs_past_blend") if kind == "snowfall" else None}
        rec[kind]["survives"] = all(rec[kind][k]["ours_over"][rec[kind][k]["best_rival"]]["skill_95pct"][0] > 0 for k in ("sentinel2", "own_record"))
    RESULT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    line = lambda g: f"{g['skill']:+.3f} {np.round(g['skill_95pct'], 3)} {g['winters_better']}/{g['winters']}"  # noqa: E731
    for kind in base:
        for k in ("sentinel2", "own_record", "landsat"):
            if k in rec[kind]:
                j = rec[kind][k]
                print(f"\n{kind} {k}: {j['n']} cases, {j['snow']} snowy on {j['snow_dates']} days\n  error", {m: round(v, 5) for m, v in j["error"].items()},
                      "\n  expected", {m: round(v) for m, v in j["expected"].items()})
                for r, g in j["ours_over"].items():
                    print("  ours over", r, line(g), "<- best rival" if r == j["best_rival"] else "")
                for x in ("noaa_with_terrain_over_best", "same_winters"):
                    if j[x]:
                        print(" ", x, line(j[x]))
        print(kind, "SURVIVES" if rec[kind]["survives"] else "DOES NOT SURVIVE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
