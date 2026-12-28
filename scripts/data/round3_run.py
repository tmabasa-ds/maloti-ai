"""Score round 3 on the development winters, as set out in docs/ROUND_3_DESIGN.md.

    python scripts/data/round3_run.py --gefs-dir /path/to/gefs --out data/practice/round3.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from maloti import practice, round3
from maloti.evaluation import evaluate
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402

RIVALS = ("seasonal", "raw_forecast", "satellite", "satellite_weather", "satellite_3", "maloti")
RECENT = 2021


def pairs(names):
    new = [n for n in names if n not in RIVALS]
    out = [(n, "maloti") for n in new] + [(m, r) for m in ("maloti", "maloti_3", "maloti_3_aqua") for r in RIVALS if r != m]
    return [q for q in dict.fromkeys(out) if set(q) <= set(names)]


def block(p: pd.DataFrame, names, proto) -> dict:
    u = proto["uncertainty"]
    return {"site_mornings": len(p), "snowy": int(p.y.sum()), "how_often": float(p.y.mean()), "average_forecast": {n: float(p[n].mean()) for n in names},
            "scores": {n: evaluate(p.y, p[n]) for n in names},
            "comparisons": [practice.compare(p, m, a, u["bootstrap_draws"], u["seed"]) for m, a in pairs(names)]}


def show(title, b):
    print(f"\n{title}: {b['snowy']} snowy of {b['site_mornings']} ({b['how_often']:.4f})")
    for n, s in b["scores"].items():
        print(f"  {n:20s} brier {s['brier']:.5f}  auc {s['roc_auc']:.3f}  ap {s['average_precision']:.3f}  average forecast {b['average_forecast'][n]:.4f}")
    for c in b["comparisons"]:
        print(f"  {c['model']} vs {c['against']}: {c['skill']:+.3f} [{c['skill_95pct'][0]:+.3f}, {c['skill_95pct'][1]:+.3f}] better in {c['winters_better']}/{c['winters']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--predictions", help="also save the out-of-sample predictions here, one file per snow rule")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    sites, obs, sentinel = (pd.read_csv(DATA / f) for f in ("sites.csv", "labels.csv.gz", "sentinel2.csv.gz"))
    aqua_file = DATA / "labels_aqua.csv.gz"
    aqua = pd.read_csv(aqua_file) if aqua_file.exists() else None
    feats = features(Path(a.gefs_dir), sites)
    blends = {n: c for n, c in round3.EXTRA.items() if aqua is not None or "aqua" not in n}
    names = [*RIVALS, *(n for n in blends if n not in RIVALS)]
    fit = ["seasonal", "raw_forecast", *(f"{n}_{k}" for n in [*practice.ROUND_2, *blends] for k in ("logistic", "trees"))]
    rec = {"schema": "maloti.round3/1", "design": "docs/ROUND_3_DESIGN.md", "aqua": aqua is not None}
    for rule in round3.SHARE:
        d = round3.table(sites, obs, feats, proto, rule, aqua)
        p = practice.predict(d, proto, names=fit, blends=blends)
        if a.predictions:
            p.round(6).to_csv(f"{a.predictions}_{rule}.csv.gz", index=False)
        seen = p[p.y.notna()].astype({"y": int})
        rec[rule] = {"all_winters": block(seen, names, proto), "recent_winters": block(seen[seen.winter >= RECENT], names, proto),
                     "sentinel2": block(round3.referee(p, sentinel), names, proto)}
        for part, b in rec[rule].items():
            show(f"{rule} / {part}", b)
        sys.stdout.flush()
    Path(a.out).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
