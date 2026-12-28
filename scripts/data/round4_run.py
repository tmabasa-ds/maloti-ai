"""Round 4 on the development winters, scored as docs/ROUND_4_DESIGN.md says. Writes data/practice/round4.json.

    python scripts/data/round4_run.py --gefs-dir /path/to/gefs --save /tmp/round4.pkl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import practice, round3, round4
from maloti.evaluation import evaluate
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402

OLD, SHIFT = round3.CHOSEN, "maloti_3_shifted"


def agreement(label: pd.DataFrame, truth: pd.DataFrame) -> dict:
    """How well a label matches a sharper satellite on mornings that one saw clearly. A morning without a label counts as a miss if there was snow."""
    m = truth[truth.kind != round4.CLOUDY].merge(label, on=round4.KEY, how="left", validate="1:1")
    snow, said = m.kind == round4.SNOW, m.y == 1
    hit, miss, false = int((snow & said).sum()), int((snow & ~said).sum()), int((~snow & said).sum())
    return {"mornings": len(m), "snow": int(snow.sum()), "labelled": float(m.y.notna().mean()), "hits": hit, "misses": miss, "false_alarms": false,
            "found": hit / (hit + miss), "right_when_snow": hit / max(hit + false, 1), "agreement": hit / (hit + miss + false)}


def judge(p: pd.DataFrame, truth: pd.DataFrame, terra: pd.DataFrame, u: dict) -> dict:
    r = round3.referee(p, truth).merge(terra, on=round4.KEY, how="left", validate="1:1")
    models = [OLD, SHIFT, *round4.BLENDS, "raw_forecast"]

    def part(q):
        return {"mornings": len(q), "snow": float(q.y.mean()), "said": {m: float(q[m].mean()) for m in models}, "brier": {m: float(((q[m] - q.y) ** 2).mean()) for m in models}}
    pairs = [(round4.CHOSEN, OLD), (SHIFT, OLD), *((round4.CHOSEN, x) for x in (SHIFT, "raw_forecast", round4.SATELLITE_ONLY, round4.NO_TERRAIN)), (OLD, "raw_forecast")]
    return {**part(r), "scores": {m: evaluate(r.y, r[m]) for m in models}, "gain": [practice.compare(r, a, b, u["bootstrap_draws"], u["seed"]) for a, b in pairs],
            "terra_labelled": part(r[r.terra.notna()]), "terra_blank": part(r[r.terra.isna()]), "reliability": {m: practice.reliability(r, m) for m in (OLD, round4.CHOSEN)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--out", type=Path, default=DATA / "round4.json")
    ap.add_argument("--save", help="also save the held-out chances here")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    names = ("sites.csv", "labels.csv.gz", "labels_aqua.csv.gz", "raw_terra.csv.gz", "raw_aqua.csv.gz", "sentinel2.csv.gz", "landsat.csv.gz")
    sites, terra, aqua, raw_t, raw_a, sentinel, landsat = (pd.read_csv(DATA / f) for f in names)
    d = round3.table(sites, terra, features(Path(a.gefs_dir), sites), proto, "wide", aqua)
    old = practice.predict(d, proto, names=[f"{OLD}_logistic", f"{OLD}_trees"], blends={OLD: round3.FAIR[OLD]})
    day = round4.measured(terra, aqua, raw_t, raw_a, min(s.test_year for s in proto.stages))
    readers = round4.Readers(day, sentinel, proto)
    reads = {w: readers.read(w) for w in (None, *sorted(readers.known))}
    current = d[["site_id", "date", "y"]]
    rec: dict = {"schema": "maloti.round4/1", "reader": {}}
    for name, truth in (("sentinel2", sentinel), ("landsat", landsat)):
        s = round4.seen_by(truth)
        rec["reader"][name] = {"current": agreement(current, s), "repaired": agreement(reads[None][["site_id", "date", "y"]], s)}
        for k, v in rec["reader"][name].items():
            print(name, k, {q: round(x, 3) for q, x in v.items()}, flush=True)
    tables = {w: round4.with_reading(d, r, sites, proto) for w, r in reads.items()}
    p = round4.predict(tables, proto)
    p[OLD] = old[OLD].to_numpy()
    if not (p[round4.KEY].to_numpy() == old[round4.KEY].to_numpy()).all():
        raise SystemExit("Rows are out of step")
    p[SHIFT] = round4.shifted(p, OLD, sentinel)
    if a.save:
        p.to_pickle(a.save)
    rec["snow_mornings"] = {k: {"snow": int(y.sum()), "labelled": int(y.notna().sum())} for k, y in (("current", current.y), ("repaired", tables[None].y))}
    t = current.rename(columns={"y": "terra"})
    recent = sentinel[pd.to_datetime(sentinel.date).dt.year >= 2021]
    rec["judges"] = {"sentinel2": judge(p, sentinel, t, u), "sentinel2_recent": judge(p, recent, t, u), "landsat": judge(p, landsat, t, u)}
    own = p[p.y.notna()].astype({"y": int})
    rec["repaired_label"] = {"mornings": len(own), "snow": float(own.y.mean()), "said": float(own[round4.CHOSEN].mean()), "auc": evaluate(own.y, own[round4.CHOSEN])["roc_auc"],
                             "gain": [practice.compare(own, round4.CHOSEN, x, u["bootstrap_draws"], u["seed"]) for x in ("raw_forecast", round4.SATELLITE_ONLY, round4.NO_TERRAIN)]}
    a.out.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print(rec["snow_mornings"])
    for name, j in rec["judges"].items():
        print(f"\n{name}: {j['mornings']} mornings, snow {j['snow']:.4f}")
        print("  said ", {k: round(v, 4) for k, v in j["said"].items()})
        print("  brier", {k: round(v, 4) for k, v in j["brier"].items()}, "auc", {k: round(v["roc_auc"], 3) for k, v in j["scores"].items()})
        for g in j["gain"]:
            print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
        for k in ("terra_labelled", "terra_blank"):
            print("  ", k, j[k]["mornings"], "snow", round(j[k]["snow"], 3), "said", {m: round(j[k]["said"][m], 3) for m in (OLD, SHIFT, round4.CHOSEN)})
    print("\nown label", rec["repaired_label"]["snow"], rec["repaired_label"]["said"], [(g["against"], np.round(g["skill"], 3), np.round(g["skill_95pct"], 3)) for g in rec["repaired_label"]["gain"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
