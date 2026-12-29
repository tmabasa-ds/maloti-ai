"""Round 9, as docs/ROUND_9_DESIGN.md says: the VIIRS reader taught by the MODIS reader as well as by Sentinel-2.

    python scripts/data/round9_run.py --gefs-dir /path/to/gefs --later-dir /path/to/later --work /tmp/round8     (needs round8_run.py's files there)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import review, round3, round8
from maloti.protocol import load_protocol
from maloti.round4 import KEY

sys.path.insert(0, str(Path(__file__).parent))
from round7_run import DATA, ROOT, Data, read_all  # noqa: E402
from round8_run import BOTH, NOAA, fit  # noqa: E402

PAIRS = {"eyes_viirs": "viirs_9", "afternoon": "afternoon_9"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("gefs-dir", "later-dir", "work"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    a = ap.parse_args(argv)
    np.random.seed(0)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    fresh, u = review.late(proto, -1), proto["uncertainty"]
    data = {"viirs_9": Data(a.gefs_dir, proto, 2024, 2024), "afternoon_9": Data(a.later_dir, fresh, 2024, 2024)}
    sentinel, passes = read_all(("sentinel2", "sentinel2_teaching")), read_all(("viirs_raw",))
    parts, seen = [], {"round8": [], "round9": []}
    for w in round8.SCORED:
        modis = data["viirs_9"].readers.read(w)
        reads = {"round8": round8.ViirsReader(passes, sentinel, proto).read(w), "round9": round8.ViirsReader(passes, sentinel, proto, modis).read(w)}
        for n, r in reads.items():
            seen[n].append(round8.found(r, sentinel) | {"winter": w})
        p = None
        for name, d in data.items():
            t, _ = d.table(w, round8.EYES)
            q = round8.inputs(d.d, reads["round9"], d.weather, d.days, d.sites, d.proto, round8.EYES)
            q = q[KEY].assign(**{name: fit("eyes", t, round8.EYES, proto).predict_proba(q[round8.EYES])[:, 1]})
            p = q if p is None else p.merge(q, on=KEY, validate="1:1")
        parts.append(p)
        print(w, "done", flush=True)
    old = pd.read_pickle(a.work / "afternoon.pkl").rename(columns={NOAA: "noaa_later_run", "noaa_early_run": NOAA})
    p = old.merge(pd.concat(parts), on=KEY, how="left", validate="1:1").dropna(subset=["ens_most_blend", "ifs_most_blend"])
    p.to_pickle(a.work / "round9.pkl")
    judges = {"sentinel2": (round3.referee(p, read_all(("sentinel2",))), "ens_most_blend"), "own_record": (p[p.y.notna()].astype({"y": int}), "ifs_most_blend")}
    rec: dict = {"schema": "maloti.round9/1", "readers": seen, "judges": {}}
    for k, (q, best) in judges.items():
        q = q.assign(**{BOTH: (q[NOAA] + q[best]) / 2})
        names = ["eyes_viirs", "viirs_9", "afternoon", "afternoon_9", "alike", NOAA, "noaa_later_run", best, BOTH]
        rec["judges"][k] = {"mornings": len(q), "error": {m: float(((q[m] - q.y) ** 2).mean()) for m in names}, "calls": {m: review.calls(q, m) for m in names[:5]},
                            "gain": [review.compare(q, m, r, u["bootstrap_draws"], u["seed"]) for m, r in
                                     (("viirs_9", "eyes_viirs"), ("afternoon_9", "afternoon"), ("viirs_9", "alike"), ("afternoon_9", "alike"), ("viirs_9", NOAA), ("viirs_9", best), ("viirs_9", BOTH),
                                      ("afternoon_9", "noaa_later_run"))]}
        print(k, {m: round(v, 5) for m, v in rec["judges"][k]["error"].items()})
        for g in rec["judges"][k]["gain"]:
            print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")

    def share(rows, what, of):
        return sum(r[what] * r[of] for r in rows) / sum(r[of] for r in rows)
    found = {n: {"snowy": share(r, "snowy_read_as_snow", "snowy"), "bare": share(r, "bare_read_as_snow", "bare")} for n, r in seen.items()}
    e = rec["judges"]["sentinel2"]["error"]
    rec["found"] = found
    rec["conditions"] = {"finds_more_snow": found["round9"]["snowy"] > found["round8"]["snowy"] and found["round9"]["bare"] <= 0.01, "less_error": all(e[n] < e[o] for o, n in PAIRS.items())}
    rec["passed"] = all(rec["conditions"].values())
    (DATA / "round9.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print(found, rec["conditions"], "PASSED" if rec["passed"] else "NOT PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
