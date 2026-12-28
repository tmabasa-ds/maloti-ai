"""The published development scores: the chosen model on the main snow rule (NDSI at least 0.1), against like-for-like rivals.

    python scripts/data/main_scores.py --gefs-dir /path/to/gefs

Writes data/practice/main_scores.json, which scripts/site/practice_summary.py turns into the website's numbers.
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

RULE = "wide"
RIVALS = {"raw_forecast": "raw_forecast", "satellite": round3.SATELLITE_ONLY, "no_terrain": round3.NO_TERRAIN, "seasonal": "seasonal"}
RECENT = 2021


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--out", type=Path, default=DATA / "main_scores.json")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    sites, obs, aqua, sentinel = (pd.read_csv(DATA / f) for f in ("sites.csv", "labels.csv.gz", "labels_aqua.csv.gz", "sentinel2.csv.gz"))
    d = round3.table(sites, obs, features(Path(a.gefs_dir), sites), proto, RULE, aqua)
    fit = ["seasonal", "raw_forecast", *(f"{n}_{k}" for n in round3.FAIR for k in ("logistic", "trees"))]
    every = practice.predict(d, proto, names=fit, blends=round3.FAIR)
    seen = every[every.y.notna()].astype({"y": int})
    far = practice.predict(d[d.y.notna()], proto, names=fit, blends=round3.FAIR, region=practice.regions(sites)).astype({"y": int})
    m = round3.CHOSEN

    def part(p):
        return {"site_mornings": len(p), "snowy": int(p.y.sum()), "average_forecast": float(p[m].mean()), "how_often": float(p.y.mean()),
                "scores": {n: evaluate(p.y, p[c]) for n, c in {"maloti": m, **RIVALS}.items()},
                "gain": {n: practice.compare(p, m, c, u["bootstrap_draws"], u["seed"]) for n, c in RIVALS.items()}}

    sq = pd.DataFrame({c: (seen[c] - seen.y) ** 2 for c in (m, *RIVALS.values())}).groupby(seen.winter).sum()
    spells = practice.spells(seen)
    count = seen.groupby("winter").y.agg(["size", "sum"])
    recent = seen[seen.winter >= RECENT]
    marks = {"forecast": ["raw_forecast"], "forecast_and_satellite": ["raw_forecast", round3.SATELLITE_ONLY],
             "forecast_satellite_and_no_terrain": ["raw_forecast", round3.SATELLITE_ONLY, round3.NO_TERRAIN]}
    rec = {"schema": "maloti.main-scores/1", "rule": {"name": RULE, "ndsi_min": 0.1, "column": round3.SHARE[RULE]}, "model": m, "rivals": RIVALS,
           "all": part(seen), "unseen_places": part(far), "recent": part(recent), "sentinel2": part(round3.referee(every, sentinel)),
           "winters": [{"year": int(y), "clear": int(count["size"][y]), "snowy": int(count["sum"][y]), "spells": int(spells[y]),
                        **{n: float(1 - sq[m][y] / sq[c][y]) for n, c in RIVALS.items()}} for y in sq.index],
           "reliability": practice.reliability(seen, m),
           "chance_of_yes_two_winters": {k: {"all": round3.chance_of_yes(seen, m, r, 2, 1000, u["seed"]), "recent": round3.chance_of_yes(recent, m, r, 2, 1000, u["seed"])}
                                         for k, r in marks.items()}}
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for name in ("all", "unseen_places", "recent", "sentinel2"):
        r = rec[name]
        print(f"\n{name}: {r['snowy']}/{r['site_mornings']}, said {r['average_forecast']:.4f}, was {r['how_often']:.4f}, auc", {k: round(v["roc_auc"], 3) for k, v in r["scores"].items()})
        for n, g in r["gain"].items():
            print(f"  against {n}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] better in {g['winters_better']}/{g['winters']}")
    print({w["year"]: round(w["raw_forecast"], 3) for w in rec["winters"]})
    print([(round(r["forecast"], 3), round(r["observed"], 3), r["n"]) for r in rec["reliability"]], rec["chance_of_yes_two_winters"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
