"""Round 5 on the development winters, scored as docs/ROUND_5_DESIGN.md says. Writes data/practice/round5.json.

    python scripts/data/round5_run.py --gefs-dir /path/to/gefs --save /tmp/round5.pkl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from maloti import practice, round3, round4, round5
from maloti.evaluation import evaluate
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402

OLD = round3.CHOSEN


def judge(p: pd.DataFrame, truth: pd.DataFrame, terra: pd.DataFrame, pairs: list, u: dict) -> dict:
    r = round3.referee(p, truth).merge(terra, on=round4.KEY, how="left", validate="1:1")
    models = sorted({m for q in pairs for m in q})

    def part(q):
        return {"mornings": len(q), "snow": float(q.y.mean()), "said": {m: float(q[m].mean()) for m in models}, "brier": {m: float(((q[m] - q.y) ** 2).mean()) for m in models}}
    return {**part(r), "scores": {m: evaluate(r.y, r[m]) for m in models}, "gain": [practice.compare(r, a, b, u["bootstrap_draws"], u["seed"]) for a, b in pairs],
            "terra_labelled": part(r[r.terra.notna()]), "terra_blank": part(r[r.terra.isna()]), "reliability": {m: practice.reliability(r, m) for m in models}}


def chances(d, sites, terra, aqua, raw_t, raw_a, sentinel, weather, proto) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Held-out chances of every model, then of the chosen model and its like-for-like rivals at places they never saw."""
    old = practice.predict(d, proto, names=[f"{OLD}_logistic", f"{OLD}_trees"], blends={OLD: round3.FAIR[OLD]})
    readers = round5.Readers(round4.measured(terra, aqua, raw_t, raw_a, min(s.test_year for s in proto.stages)), sentinel, proto)
    tables = {}
    for w in (None, *sorted(readers.known)):
        r = readers.read(w)
        tables[w] = round5.with_amount(round4.with_reading(d, r, sites, proto), r, weather, sites, proto).astype({c: "float32" for c in (*round5.AMOUNT, *round5.TREND)})
    blends = {**round5.CANDIDATES, **round5.RIVALS, **round5.DEEP_RIVALS, round4.CHOSEN: round4.BLENDS[round4.CHOSEN]}
    p = round4.predict(tables, proto, blends, build=round5.build)
    if not (p[round4.KEY].to_numpy() == old[round4.KEY].to_numpy()).all():
        raise SystemExit("Rows are out of step")
    p[OLD] = old[OLD].to_numpy()
    return p, round4.predict(tables, proto, {round5.CHOSEN: round5.CANDIDATES[round5.CHOSEN], **round5.DEEP_RIVALS}, build=round5.build, sites=sites)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--out", type=Path, default=DATA / "round5.json")
    ap.add_argument("--save", help="also save the held-out chances here, and those at unseen places beside them")
    ap.add_argument("--load", help="score chances saved earlier instead of fitting again")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    names = ("sites.csv", "labels.csv.gz", "labels_aqua.csv.gz", "raw_terra.csv.gz", "raw_aqua.csv.gz", "sentinel2.csv.gz", "landsat.csv.gz")
    sites, terra, aqua, raw_t, raw_a, sentinel, landsat = (pd.read_csv(DATA / f) for f in names)
    weather = features(Path(a.gefs_dir), sites)
    d = round3.table(sites, terra, weather, proto, "wide", aqua)
    if a.load:
        p, far = pd.read_pickle(a.load), pd.read_pickle(f"{a.load}.unseen")
    else:
        p, far = chances(d, sites, terra, aqua, raw_t, raw_a, sentinel, weather, proto)
    if a.save:
        p.to_pickle(a.save)
        far.to_pickle(f"{a.save}.unseen")
    own = p[p.y.notna()].astype({"y": int})
    choice = {m: float(((own[m] - own.y) ** 2).mean()) for m in (*round5.CANDIDATES, round4.CHOSEN)}
    best = min(round5.CANDIDATES, key=choice.get)
    print("choice on the repaired label", {k: round(v, 5) for k, v in choice.items()}, "->", best, flush=True)
    t = d[["site_id", "date", "y"]].rename(columns={"y": "terra"})
    pairs = [(best, x) for x in (OLD, round4.CHOSEN, "raw_forecast", round5.SATELLITE_ONLY, round5.NO_TERRAIN, *round5.DEEP_RIVALS)]
    recent = sentinel[pd.to_datetime(sentinel.date).dt.year >= 2021]
    rec = {"schema": "maloti.round5/1", "choice": choice, "chosen": best,
           "judges": {"sentinel2": judge(p, sentinel, t, pairs, u), "sentinel2_recent": judge(p, recent, t, pairs, u), "landsat": judge(p, landsat, t, pairs, u)},
           "repaired_label": {"mornings": len(own), "snow": float(own.y.mean()), "said": float(own[best].mean()), "scores": evaluate(own.y, own[best]),
                              "gain": [practice.compare(own, best, x, u["bootstrap_draws"], u["seed"]) for _, x in pairs[1:]]}}
    seen = far[far.y.notna()].astype({"y": int})
    rec["unseen_places"] = {"said": float(seen[best].mean()), "scores": evaluate(seen.y, seen[best]),
                            "gain": [practice.compare(seen, best, x, u["bootstrap_draws"], u["seed"]) for x in ("raw_forecast", *round5.DEEP_RIVALS)]}
    s, x = rec["judges"]["sentinel2"], rec["judges"]["landsat"]
    rec["accepted"] = all(j["gain"][0]["skill_95pct"][0] > 0 and abs(j["said"][best] - j["snow"]) < abs(j["said"][OLD] - j["snow"]) for j in (s, x))
    a.out.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    for name, j in rec["judges"].items():
        print(f"\n{name}: {j['mornings']} mornings, snow {j['snow']:.4f}, said", {k: round(v, 4) for k, v in j["said"].items()}, "auc", {k: round(v["roc_auc"], 3) for k, v in j["scores"].items()})
        for g in j["gain"]:
            print(f"  over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
        for k in ("terra_labelled", "terra_blank"):
            print("  ", k, j[k]["mornings"], "snow", round(j[k]["snow"], 3), "said", round(j[k]["said"][OLD], 3), "->", round(j[k]["said"][best], 3))
    print("\nown label", [(g["against"], round(g["skill"], 3), [round(v, 3) for v in g["skill_95pct"]]) for g in rec["repaired_label"]["gain"]], "accepted:", rec["accepted"])
    print("unseen places", [(g["against"], round(g["skill"], 3), [round(v, 3) for v in g["skill_95pct"]]) for g in rec["unseen_places"]["gain"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
