"""The published development scores: the round 7 model against like-for-like rivals.

    python scripts/data/round7_run.py exam --gefs-dir /path/to/gefs --work /tmp/round7   (then the same with rest)
    python scripts/data/review_run.py rival --gefs-dir /path/to/gefs --work /tmp/round7   (then the same with every)
    python scripts/data/main_scores.py --work /tmp/round7

The two sharper satellites, the last four winters and unseen places are scored as in the exam: trained on 2000 to 2019, asked about
2021 to 2024. The 24 winters are scored with each one held out in turn. Ranges draw winters, then days within each winter (review.compare).

Writes data/practice/main_scores.json, which scripts/site/practice_summary.py turns into the website's numbers, and
data/practice/snow_reading.csv.gz, the snow reader's own record of every site-morning.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from maloti import practice, review, round3, round4, round5, round7
from maloti.evaluation import evaluate
from maloti.protocol import load_protocol

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "practice"
MODEL = "alike"
RIVALS = {"noaa_terrain": review.TERRAIN_RIVAL, "raw_forecast": "raw_forecast", "satellite": "satellite_wide", "no_terrain": "no_terrain_wide"}
HEAVY = 0.5


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True, help="the --work folder of round7_run.py")
    ap.add_argument("--out", type=Path, default=DATA / "main_scores.json")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    names = ("labels.csv.gz", "labels_aqua.csv.gz", "raw_terra.csv.gz", "raw_aqua.csv.gz", "sentinel2.csv.gz", "landsat.csv.gz", "landsat_exam.csv.gz")
    terra, aqua, raw_t, raw_a, sentinel, landsat, fresh = (pd.read_csv(DATA / f) for f in names)
    exam = pd.read_pickle(a.work / "exam_review.pkl")
    seen, far, recent = (p[p.y.notna()].astype({"y": int}) for p in (pd.read_pickle(a.work / "every_review.pkl"), pd.read_pickle(a.work / "far_review.pkl"), exam))
    taught = pd.concat([sentinel, pd.read_csv(DATA / "sentinel2_teaching.csv.gz")], ignore_index=True)
    more = [pd.concat([f, pd.read_csv(DATA / f"{n}_2020.csv.gz")], ignore_index=True) for f, n in ((terra, "labels_terra"), (aqua, "labels_aqua"), (raw_t, "raw_terra"), (raw_a, "raw_aqua"))]
    read = round5.Readers(round4.measured(*more, min(s.test_year for s in proto.stages)), taught, proto).read()
    read = read[read.date.dt.year != round7.LAST_TAUGHT]  # 2020 teaches the reader but has no forecasts to grade
    read.assign(date=read.date.dt.strftime("%Y-%m-%d"), snow=read.y.astype("Int64"))[["site_id", "date", "snow", "amount"]].round(3).to_csv(
        DATA / "snow_reading.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})

    def part(p):
        return {"site_mornings": len(p), "snowy": int(p.y.sum()), "average_forecast": float(p[MODEL].mean()), "how_often": float(p.y.mean()),
                "scores": {n: evaluate(p.y, p[c]) for n, c in {"maloti": MODEL, **RIVALS}.items()},
                "gain": {n: review.compare(p, MODEL, c, u["bootstrap_draws"], u["seed"]) for n, c in RIVALS.items()},
                "calls": {n: review.calls(p, c) for n, c in {"maloti": MODEL, **RIVALS}.items()}, "snowy_days": int(p[p.y == 1].date.nunique())}

    def hidden(truth):
        """Mornings a sharper satellite saw snow on over half the ground, and on how many of them Terra's own snow map gave a reading."""
        heavy = truth[(truth.valid_fraction >= round4.CLEAR_MIN) & (truth.snow_share > HEAVY)]
        t = heavy.merge(terra[["site_id", "date", "valid_fraction"]], on=["site_id", "date"], how="left", suffixes=("", "_terra"))
        return {"mornings": len(t), "terra": int((t.valid_fraction_terra >= round4.CLEAR_MIN).sum())}

    sq = pd.DataFrame({c: (seen[c] - seen.y) ** 2 for c in (MODEL, *RIVALS.values())}).groupby(seen.winter).sum()
    spells = practice.spells(seen)
    count = seen.groupby("winter").y.agg(["size", "sum"])
    marks = {"forecast": ["raw_forecast"], "forecast_and_satellite": ["raw_forecast", RIVALS["satellite"]], "noaa_terrain_and_satellite": [review.TERRAIN_RIVAL, RIVALS["satellite"]],
             "all_four": list(RIVALS.values())}
    by_sentinel, by_landsat = round3.referee(exam, sentinel[sentinel.date.str[:4].astype(int) >= min(round7.EXAM)]), round3.referee(exam, fresh)
    agree = json.loads((DATA / "round4.json").read_text(encoding="utf-8"))["reader"]
    rec = {"schema": "maloti.main-scores/4", "model": MODEL, "rivals": RIVALS, "all": part(seen), "unseen_places": part(far), "recent": part(recent),
           "sentinel2": part(by_sentinel), "landsat": part(by_landsat),
           "hidden_snow": {"sentinel2": hidden(sentinel), "landsat": hidden(landsat)},
           "reader": {k: {n: {q: v[n][q] for q in ("found", "right_when_snow", "agreement")} for n in ("current", "repaired")} for k, v in agree.items()},
           "winters": [{"year": int(y), "clear": int(count["size"][y]), "snowy": int(count["sum"][y]), "spells": int(spells[y]),
                        **{n: float(1 - sq[MODEL][y] / sq[c][y]) for n, c in RIVALS.items()}} for y in sq.index],
           "reliability": practice.reliability(seen, MODEL), "exam_winters": list(round7.EXAM),
           "chance_of_yes_two_winters": {k: {"all": round3.chance_of_yes(seen, MODEL, r, 2, 1000, u["seed"]), "recent": round3.chance_of_yes(recent, MODEL, r, 2, 1000, u["seed"]),
                                             "sentinel2": round3.chance_of_yes(by_sentinel, MODEL, r, 2, 1000, u["seed"]), "landsat": round3.chance_of_yes(by_landsat, MODEL, r, 2, 1000, u["seed"])}
                                         for k, r in marks.items()}}
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for name in ("all", "unseen_places", "recent", "sentinel2", "landsat"):
        r = rec[name]
        print(f"\n{name}: {r['snowy']}/{r['site_mornings']}, said {r['average_forecast']:.4f}, was {r['how_often']:.4f}, auc", {k: round(v["roc_auc"], 3) for k, v in r["scores"].items()})
        for n, g in r["gain"].items():
            print(f"  against {n}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] better in {g['winters_better']}/{g['winters']}")
    print({w["year"]: round(w["raw_forecast"], 3) for w in rec["winters"]}, rec["hidden_snow"], rec["reader"])
    print([(round(r["forecast"], 3), round(r["observed"], 3), r["n"]) for r in rec["reliability"]], rec["chance_of_yes_two_winters"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
