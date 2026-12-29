"""Round 6 on the development winters, scored as docs/ROUND_6_DESIGN.md says. Writes data/practice/round6.json.

    python scripts/data/round6_run.py --gefs-dir /path/to/gefs --round5 /tmp/round5.pkl --save /tmp/round6.pkl

`--round5` is what round5_run.py --save wrote. The judges are only opened once the choice is made.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import practice, round3, round4, round5, round6
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402
from round5_run import judge  # noqa: E402

OLD, LAST = round3.CHOSEN, round5.CHOSEN


def tables(gefs_dir, sites, terra, aqua, raw_t, raw_a, sentinel, proto, columns):
    """One table per winter the reader learned from, one under None for the rest, holding only the columns asked for."""
    weather = features(Path(gefs_dir), sites)
    d = round3.table(sites, terra, weather, proto, "wide", aqua)
    readers = round5.Readers(round4.measured(terra, aqua, raw_t, raw_a, min(s.test_year for s in proto.stages)), sentinel, proto)
    out = {}
    for w in (None, *sorted(readers.known)):
        r = readers.read(w)
        t = round6.with_days(round5.with_amount(round4.with_reading(d, r, sites, proto), r, weather, sites, proto), r, proto)
        t = t[["site_id", "date", "winter", "y", *columns]]
        out[w] = t.astype({c: "float32" for c in t.select_dtypes("float64") if c != "y"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--round5", required=True)
    ap.add_argument("--out", type=Path, default=DATA / "round6.json")
    ap.add_argument("--save", required=True)
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    names = ("sites.csv", "labels.csv.gz", "labels_aqua.csv.gz", "raw_terra.csv.gz", "raw_aqua.csv.gz", "sentinel2.csv.gz")
    sites, terra, aqua, raw_t, raw_a, sentinel = (pd.read_csv(DATA / f) for f in names)
    p = pd.read_pickle(a.round5)
    columns = sorted({"elevation_m", *(c for v in round6.CANDIDATES.values() for c in v)})
    t = tables(a.gefs_dir, sites, terra, aqua, raw_t, raw_a, sentinel, proto, columns)
    for n, cols in round6.CANDIDATES.items():
        q = round4.predict(t, proto, {n: cols}, names=(), build=round6.build, kinds=("trees",))
        if not (q[round4.KEY].to_numpy() == p[round4.KEY].to_numpy()).all() or not np.array_equal(q.y, p.y, equal_nan=True):
            raise SystemExit("Rows are out of step with round 5")
        p[n] = q[n].to_numpy()
        own = p[p.y.notna()]
        print(n, "error on our own record", round(float(((own[n] - own.y) ** 2).mean()), 5), "round 5", round(float(((own[LAST] - own.y) ** 2).mean()), 5), flush=True)
    p.to_pickle(a.save)
    own = p[p.y.notna()].astype({"y": int})
    choice = {m: float(((own[m] - own.y) ** 2).mean()) for m in (*round6.CANDIDATES, LAST)}
    best = min(round6.CANDIDATES, key=choice.get)
    seen = terra.assign(date=pd.to_datetime(terra.date), terra=(terra.valid_fraction >= round4.CLEAR_MIN).where(terra.valid_fraction >= round4.CLEAR_MIN))[["site_id", "date", "terra"]]
    pairs = [(best, x) for x in (OLD, LAST, "raw_forecast")]
    rec = {"schema": "maloti.round6/1", "choice": choice, "chosen": best, "own_record": {"said": float(own[best].mean()), "seen": float(own.y.mean()),
           "gain": [practice.compare(own, best, x, u["bootstrap_draws"], u["seed"]) for _, x in pairs]},
           "judges": {"sentinel2": judge(p, sentinel, seen, pairs, u), "landsat": judge(p, pd.read_csv(DATA / "landsat.csv.gz"), seen, pairs, u)}}
    rec["conditions"] = {k: {"error": j["gain"][0]["skill_95pct"][0] > 0, "average": abs(j["said"][best] - j["snow"]) < abs(j["said"][OLD] - j["snow"])} for k, j in rec["judges"].items()}
    rec["accepted"] = all(v for c in rec["conditions"].values() for v in c.values())
    a.out.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print("chosen", best, choice)
    for k, j in rec["judges"].items():
        print(k, "seen", round(j["snow"], 4), "said", {m: round(v, 4) for m, v in j["said"].items()},
              [(g["against"], round(g["skill"], 3), [round(v, 3) for v in g["skill_95pct"]]) for g in j["gain"]])
    print(rec["conditions"], "accepted:", rec["accepted"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
