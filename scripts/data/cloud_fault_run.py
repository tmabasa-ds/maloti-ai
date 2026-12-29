"""Score the cloud-fault test (docs/CLOUD_FAULT_DESIGN.md) for one range.

    python scripts/data/cloud_fault_run.py chances --range atlas --data DIR --fold 0 --work WORK   (folds 0 to 6)
    python scripts/data/cloud_fault_run.py score   --range atlas --data DIR --work WORK --out data/cloudfault/atlas.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import cloudfault as cf
from maloti import practice, round4, round5
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402
from round4_run import agreement  # noqa: E402

PAIRS = (("full", "blanked"), ("full", "map"), ("blanked", "map"), ("full_label_only", "blanked"), ("full_looks_only", "blanked"))


def load(a):
    """(sites, weather, terra, aqua, raw terra, raw aqua, teacher, landsat, winters, winter_of)"""
    if a.range == "maloti":  # the pilot: development winters already scored many times, and not the Landsat exam images
        def get(*names):
            f = pd.concat([pd.read_csv(DATA / f"{n}.csv.gz") for n in names], ignore_index=True)
            return f[f.date.str[:4].astype(int).between(2003, 2024)]
        sites = pd.read_csv(DATA / "sites.csv")
        w = features(a.data, sites)
        w = w[w.date.dt.year >= 2003].reset_index(drop=True)
        return (sites, w, get("labels"), get("labels_aqua"), get("raw_terra"), get("raw_aqua"), get("sentinel2"), get("landsat"), lambda d: pd.to_datetime(d).dt.year)
    import cloud_fault_ranges as r
    return r.load(a.range, a.data)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["chances", "score"])
    ap.add_argument("--range", required=True)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--fold", type=int)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    a.work.mkdir(parents=True, exist_ok=True)
    sites, weather, terra, aqua, raw_t, raw_a, teacher, landsat, winter_of = load(a)
    nasa = cf.map_record(terra, aqua)
    if a.step == "chances":
        folds = cf.fold_of(winter_of(weather.date).unique())
        held = {w for w, f in folds.items() if f == a.fold}
        first_sealed = 9999 if a.range != "maloti" else min(s.test_year for s in proto.stages)
        day = round4.measured(terra, aqua, raw_t, raw_a, first_sealed)
        readers = round5.Readers(day, teacher, proto)
        readers.winter, readers.taught_winter = winter_of(day.date).to_numpy(), winter_of(readers.taught.date).to_numpy()
        readers.known = frozenset(np.unique(readers.taught_winter))
        full = cf.read(readers, held)
        records = {"map": nasa, "blanked": cf.blank(full, nasa), "full": full}
        p = cf.fold_chances(cf.base_table(weather, sites, winter_of), records, weather, sites, winter_of, held, proto)
        p.to_pickle(a.work / f"{a.range}_{a.fold}.pkl")
        full.merge(p[["site_id", "date"]], on=["site_id", "date"]).to_pickle(a.work / f"{a.range}_{a.fold}_read.pkl")
        print(a.range, "fold", a.fold, sorted(held), len(p), flush=True)
        return 0
    u = proto["uncertainty"]
    p, full = (pd.concat([pd.read_pickle(a.work / f"{a.range}_{f}{s}.pkl") for f in range(cf.FOLDS)], ignore_index=True) for s in ("", "_read"))
    rec: dict = {"schema": "maloti.cloudfault/1", "range": a.range, "sites": len(sites), "winters": sorted(int(w) for w in p.winter.unique()), "judges": {}}
    judges = {"landsat": landsat, "sentinel2": teacher}
    if a.range == "basin":
        judges["stations"] = pd.read_csv(ROOT / "data" / "cloudfault" / "basin_stations.csv.gz").assign(valid_fraction=1.0, snow_share=lambda f: (f.swe_in >= 0.5).astype(float))
    for name, judge in judges.items():
        r = cf.on_judge(p, judge)
        seen = round4.seen_by(judge.assign(date=pd.to_datetime(judge.date)))
        seen = seen[winter_of(seen.date).isin(p.winter.unique()).to_numpy()]
        lab = r[[*cf.KEY]].merge(nasa[[*cf.KEY, "y"]], on=cf.KEY, how="left").y
        rec["judges"][name] = {
            "mornings": len(r), "winters": int(r.winter.nunique()), "snow": float(r.y.mean()), "said": {n: float(r[n].mean()) for n in cf.ARMS},
            "brier": {n: float(((r[n] - r.y) ** 2).mean()) for n in cf.ARMS},
            "gain": [practice.compare(r, m, x, u["bootstrap_draws"], u["seed"]) for m, x in PAIRS],
            "ranking": cf.ranking(r, u["bootstrap_draws"] // 10, u["seed"]),
            "heavy_said": {n: float(r.loc[r.snow_share > 0.5, n].mean()) for n in cf.ARMS},
            "reported_only_gain": practice.compare(r[lab.notna().to_numpy()], "full", "blanked", u["bootstrap_draws"], u["seed"]),
            "agreement": {n: agreement(x[[*cf.KEY, "y"]], seen) for n, x in (("map", nasa), ("full", full))},
            "blanking": cf.blanking(nasa, judge, winter_of, u["bootstrap_draws"], u["seed"]),
            "found": {n: float(((q.y_x == 1) & (q.y_y == 1)).sum() / (q.y_x == 1).sum()) for n, q in
                      ((n, r[[*cf.KEY, "y"]].merge(x[[*cf.KEY, "y"]], on=cf.KEY, how="left")) for n, x in (("map", nasa), ("full", full)))}}
        j = rec["judges"][name]
        print(f"\n{a.range} {name}: {j['mornings']} mornings, {j['winters']} winters, snow {j['snow']:.3f}, said", {k: round(v, 3) for k, v in j["said"].items()})
        for g in [*j["gain"], j["reported_only_gain"]]:
            print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
        print("  ranking", j["ranking"], "\n  agreement", {n: round(v["agreement"], 3) for n, v in j["agreement"].items()})
        print("  blanking", j["blanking"], "\n  found", j["found"], "\n  heavy said", {k: round(v, 3) for k, v in j["heavy_said"].items()})
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
