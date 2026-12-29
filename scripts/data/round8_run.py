"""Round 8, part A, as docs/ROUND_8_DESIGN.md says: the outlook fed by VIIRS alone, winters 2023 and 2024.

    python scripts/data/round8_run.py --gefs-dir /path/to/gefs --work /tmp/round8 --ecmwf ecmwf_cover.csv.gz

`--ecmwf` holds the chances of the ECMWF rivals (docs/ECMWF_RIVAL_DESIGN.md) for the same mornings. Then, for the afternoon outlook,
with a folder where gefs_later.py has replaced the files of 2023 and 2024:

    python scripts/data/round8_run.py --afternoon --gefs-dir /path/to/later --work /tmp/round8
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import review, round3, round7, round8
from maloti.protocol import load_protocol
from maloti.round4 import KEY

sys.path.insert(0, str(Path(__file__).parent))
from round7_run import DATA, ROOT, Data, read_all  # noqa: E402

MODEL, OLD, BOTH, SATS = "eyes_viirs", "alike", "both_agencies", ("snpp", "n20", "n21")
NOAA = review.TERRAIN_RIVAL
READERS = {MODEL: (None, 0), "eyes_viirs_fresh": (None, -1), **{f"eyes_{s}": ((s,), 0) for s in SATS}}


def fit(name: str, t: pd.DataFrame, cols: list[str], proto):
    t = t[(t.winter <= round8.LAST_TRAINED) & t.y.notna()]
    return round7.build(name, proto).fit(t[cols], t.y.astype(int))


def chances(a, proto) -> tuple[pd.DataFrame, dict]:
    data = Data(a.gefs_dir, proto, max(round8.SCORED), max(round8.SCORED))
    fresh = Data(a.gefs_dir, review.late(proto, -1), max(round8.SCORED), max(round8.SCORED))
    sentinel = read_all(("sentinel2", "sentinel2_teaching"))
    viirs = round8.ViirsReader(read_all(("viirs_raw",)), sentinel, proto)
    alike, rival = round7.CANDIDATES[OLD], review.RIVAL_COLUMNS[NOAA]
    columns = sorted({"elevation_m", *alike, *rival, *round8.SATELLITE})
    parts, seen = [], {}
    for w in round8.SCORED:
        t, modis = data.table(w, columns)
        now = t[t.winter == w].reset_index(drop=True)
        p = now[[*KEY, "winter", "elevation_m", "y"]].copy()
        models = {OLD: fit(OLD, t, alike, proto), NOAA: fit(NOAA, t, rival, proto), "eyes": fit("eyes", t, round8.EYES, proto), "satellite": fit("satellite", t, round8.SATELLITE, proto)}
        p[OLD], p[NOAA], p["eyes_modis"] = (models[m].predict_proba(now[c])[:, 1] for m, c in ((OLD, alike), (NOAA, rival), ("eyes", round8.EYES)))
        p["satellite_modis"] = models["satellite"].predict_proba(now[round8.SATELLITE])[:, 1]
        fresher = fit("eyes", fresh.table(w, columns)[0], round8.EYES, proto)
        reads = {"modis": modis[modis.date.dt.year == w]}
        for name, (sats, late) in READERS.items():
            r = reads[name] = viirs.read(w, sats)
            q = round8.inputs(data.d, r, data.weather, data.days, data.sites, fresh.proto if late else proto, sorted({*round8.EYES, *round8.SATELLITE}))
            q = p[KEY].merge(q, on=KEY, how="left", validate="1:1")
            p[name] = (fresher if late else models["eyes"]).predict_proba(q[round8.EYES])[:, 1]
            if name == MODEL:
                p["satellite_viirs"] = models["satellite"].predict_proba(q[round8.SATELLITE])[:, 1]
        seen[w] = {n: round8.found(r, sentinel) for n, r in reads.items() if n != "eyes_viirs_fresh"}
        parts.append(p)
        print(w, "done", flush=True)
    return pd.concat(parts, ignore_index=True), seen


def afternoon(a, proto) -> int:
    """That day's image and NOAA's 06 UTC run, against NOAA with terrain on the same later run. Trained on the 00 UTC runs up to 2022."""
    data = Data(a.gefs_dir, review.late(proto, -1), max(round8.SCORED), max(round8.SCORED))
    viirs, cols = round8.ViirsReader(read_all(("viirs_raw",)), read_all(("sentinel2", "sentinel2_teaching")), proto), review.RIVAL_COLUMNS[NOAA]
    p = pd.read_pickle(a.work / "live.pkl").rename(columns={NOAA: "noaa_early_run"})
    parts = []
    for w in round8.SCORED:
        t, _ = data.table(w, sorted({*round8.EYES, *cols}))
        now = t[t.winter == w].reset_index(drop=True)
        q = round8.inputs(data.d, viirs.read(w), data.weather, data.days, data.sites, data.proto, round8.EYES)
        q = now[KEY].merge(q, on=KEY, how="left", validate="1:1")
        parts.append(now[KEY].assign(**{NOAA: fit(NOAA, t, cols, proto).predict_proba(now[cols])[:, 1], "afternoon": fit("eyes", t, round8.EYES, proto).predict_proba(q[round8.EYES])[:, 1]}))
        print(w, "done", flush=True)
    p = p.merge(pd.concat(parts), on=KEY, how="left", validate="1:1")
    p.to_pickle(a.work / "afternoon.pkl")
    u = proto["uncertainty"]
    judges = {"sentinel2": round3.referee(p, read_all(("sentinel2",))), "own_record": p[p.y.notna()].astype({"y": int}), "landsat": round3.referee(p, read_all(("landsat_exam",)))}
    rec: dict = {"schema": "maloti.round8-afternoon/1", "scored": list(round8.SCORED), "judges": {}}
    for k, q in judges.items():
        names = ["afternoon", NOAA, "noaa_early_run", "eyes_viirs_fresh", MODEL, OLD]
        rec["judges"][k] = {"mornings": len(q), "snowy": int(q.y.sum()), "error": {m: float(((q[m] - q.y) ** 2).mean()) for m in names}, "calls": {m: review.calls(q, m) for m in names[:2]},
                            "gain": [review.compare(q, m, r, u["bootstrap_draws"], u["seed"]) for m, r in (("afternoon", NOAA), (NOAA, "noaa_early_run"), ("afternoon", OLD), ("afternoon", MODEL))]}
        print(k, json.dumps(rec["judges"][k], indent=1))
    rec["holds"] = all(rec["judges"][k]["gain"][0]["skill_95pct"][0] > 0 for k in ("sentinel2", "own_record"))
    (DATA / "round8_afternoon.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print("HOLDS" if rec["holds"] else "DOES NOT HOLD")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--ecmwf", type=Path)
    ap.add_argument("--afternoon", action="store_true")
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    if a.afternoon:
        return afternoon(a, proto)
    u = proto["uncertainty"]
    p, seen = chances(a, proto)
    e = pd.read_csv(a.ecmwf, parse_dates=["date"])
    ecmwf = [c for c in e if c.startswith(("ifs_", "ens_"))]
    p = p.merge(e[[*KEY, *ecmwf]], on=KEY, how="left", validate="1:1")
    p.to_pickle(a.work / "live.pkl")
    whole = p.dropna(subset=ecmwf)
    judges = {"sentinel2": round3.referee(whole, read_all(("sentinel2",))), "own_record": whole[whole.y.notna()].astype({"y": int}), "landsat": round3.referee(whole, read_all(("landsat_exam",)))}
    rec: dict = {"schema": "maloti.round8-live/1", "trained_to": round8.LAST_TRAINED, "scored": list(round8.SCORED), "readers": seen, "judges": {}}
    for k, q in judges.items():
        def err(m, q=q):
            return float(((q[m] - q.y) ** 2).mean())
        best = min(ecmwf, key=err)
        q = q.assign(**{BOTH: (q[NOAA] + q[best]) / 2})
        names = [*READERS, "eyes_modis", OLD, "satellite_viirs", "satellite_modis", NOAA, best, BOTH]

        def cmp(m, r, q=q):
            return review.compare(q, m, r, u["bootstrap_draws"], u["seed"])
        rec["judges"][k] = {"mornings": len(q), "snowy": int(q.y.sum()), "snowy_days": int(q[q.y == 1].date.nunique()), "snow": float(q.y.mean()), "best_ecmwf": best,
                            "error": {m: err(m, q) for m in names}, "said": {m: float(q[m].mean()) for m in names}, "calls": {m: review.calls(q, m) for m in (MODEL, OLD, NOAA)},
                            "gain": [cmp(m, r) for m in (MODEL, "eyes_viirs_fresh", OLD) for r in (NOAA, best, BOTH, "satellite_viirs")] + [cmp(MODEL, OLD), cmp("eyes_viirs_fresh", MODEL)],
                            "by_winter": {int(w): {m: float(((g[m] - g.y) ** 2).mean()) for m in names} for w, g in q.groupby("winter")}}
    s = rec["judges"]["sentinel2"]
    rec["conditions"] = {"beats_rivals": all(g["skill_95pct"][0] > 0 for g in s["gain"][:3]), "within_a_tenth_of_alike": s["error"][MODEL] <= 1.1 * s["error"][OLD]}
    rec["passed"] = all(rec["conditions"].values())
    (DATA / "round8_live.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps(seen, indent=1))
    for k, j in rec["judges"].items():
        print(f"\n{k}: {j['mornings']} mornings, {j['snowy']} snowy on {j['snowy_days']} days")
        for m, v in j["error"].items():
            print(f"  {m:20s} error {v:.5f} said {j['said'][m]:.4f} (seen {j['snow']:.4f})")
        for g in j["gain"]:
            print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
        print("  calls", j["calls"])
    print(rec["conditions"], "PASSED" if rec["passed"] else "NOT PASSED")
    return 0


if __name__ == "__main__":
    np.random.seed(0)
    raise SystemExit(main())
