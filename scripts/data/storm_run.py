"""Round 8, part B, as docs/ROUND_8_DESIGN.md says: does a network that sees all sites at once improve the model? Needs PyTorch.

    python scripts/data/storm_run.py choose --gefs-dir /path/to/gefs --work /tmp/round8     (2000 to 2019; writes data/practice/round8_choice.json)
    python scripts/data/storm_run.py exam   --gefs-dir /path/to/gefs --work /tmp/round8 --exam exam_review.pkl     (one look at 2021 to 2024)

`--exam` holds the chances of round 7 and its rivals (review_run.py rival).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from maloti import review, round3, round7, storm
from maloti.protocol import load_protocol
from maloti.round4 import KEY

sys.path.insert(0, str(Path(__file__).parent))
from round7_run import DATA, ROOT, Data, read_all  # noqa: E402

GROUPS, OLD, NEW, NET = 5, "alike", "storm_alike", "storm"
CHOICE = DATA / "round8_choice.json"
PROTO = load_protocol(ROOT / "protocol" / "protocol.json")


def pack(data: Data, scored: int | None) -> dict:
    t, r = data.table(scored, storm.COLUMNS)
    return storm.arrays(t, r, data.weather, data.sites, PROTO.image_lag_days(PROTO.lead_days_primary))


def learn(job) -> np.ndarray:
    """Chances for the days `at` from a model fitted on the days `on`: a seed of the network, or the trees of `alike`."""
    path, on, at, what, sites = job
    torch.set_num_threads(1)
    d = dict(np.load(path))
    if what != "trees":
        return storm.Storm(sites, what).fit(d, on).chances(d, at)
    x, y = d["now"][..., :-1], d["y"]
    known = ~np.isnan(y[on])
    m = round7.build(OLD, PROTO).fit(x[on][known], y[on][known].astype(int))
    return m.predict_proba(x[at].reshape(-1, x.shape[-1]))[:, 1].reshape(len(at), -1)


def run(jobs: list, workers: int) -> list[np.ndarray]:
    with ProcessPoolExecutor(workers, mp_context=get_context("spawn")) as ex:
        return list(ex.map(learn, jobs))


def choose(a) -> None:
    data = Data(a.gefs_dir, PROTO, round7.LAST_TAUGHT)
    # the winters Sentinel-2 taught fall in different groups, so each group's readers need to leave out one winter at most
    taught = {(w - 2000) % GROUPS: w for w in data.readers.known if w < round7.LAST_TAUGHT}
    jobs, held = [], []
    for g in range(GROUPS):
        path = a.work / f"choose_{g}.npz"
        np.savez(path, **pack(data, taught.get(g)))
        d = np.load(path)
        old, mine = d["winter"] < round7.LAST_TAUGHT, (d["winter"] - 2000) % GROUPS == g
        on, at = np.flatnonzero(old & ~mine), np.flatnonzero(old & mine)
        held.append((d, at))
        jobs += [(path, on, at, what, data.sites) for what in ("trees", *storm.SEEDS)]
    got, each, parts = run(jobs, a.workers), 1 + len(storm.SEEDS), []
    for g, (d, at) in enumerate(held):
        trees, *nets = got[g * each:(g + 1) * each]
        n = d["y"].shape[1]
        parts.append(pd.DataFrame({"date": np.repeat(d["days"][at], n), "winter": np.repeat(d["winter"][at], n), "y": d["y"][at].ravel(), OLD: trees.ravel(), NET: np.mean(nets, 0).ravel()}))
    p = pd.concat(parts, ignore_index=True).dropna(subset="y")
    p[NEW] = (p[OLD] + p[NET]) / 2
    if p.isna().any().any():
        raise SystemExit("A model gave no chance")
    p.to_pickle(a.work / "choice.pkl")
    u = PROTO["uncertainty"]
    gain = {m: review.compare(p, m, OLD, u["bootstrap_draws"], u["seed"]) for m in (NET, NEW)}
    error = {m: float(((p[m] - p.y) ** 2).mean()) for m in (OLD, NET, NEW)}
    # the settings were fixed on the winters of group 1, held out of groups 2 to 4, so the gain is also given without them
    apart = review.compare(p[(p.winter - 2000) % GROUPS != 1], NEW, OLD, u["bootstrap_draws"], u["seed"])
    fit = [m for m in (NET, NEW) if gain[m]["skill_95pct"][0] > 0]
    rec = {"schema": "maloti.round8-choice/1", "winters": [int(p.winter.min()), int(p.winter.max())], "mornings": len(p), "error": error, "gain": gain,
           "gain_without_the_winters_that_set_it_up": apart, "settings": storm.SETTINGS, "chosen": min(fit, key=error.get) if fit else None}
    CHOICE.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def exam(a) -> None:
    best = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"]
    if best is None:
        raise SystemExit("Nothing was chosen, so there is no exam")
    data = Data(a.gefs_dir, PROTO, max(round7.EXAM))
    path = a.work / "exam.npz"
    np.savez(path, **pack(data, None))
    d = dict(np.load(path))
    on, at = np.flatnonzero(d["winter"] < round7.LAST_TAUGHT), np.flatnonzero(np.isin(d["winter"], round7.EXAM))
    net = np.mean(run([(path, on, at, s, data.sites) for s in storm.SEEDS], a.workers), 0)
    p = pd.read_pickle(a.exam).merge(storm.long(net, d, at, data.sites, NET), on=KEY, how="left", validate="1:1")
    p[NEW] = (p[OLD] + p[NET]) / 2
    if p[NEW].isna().any():
        raise SystemExit("A morning has no chance")
    p.to_pickle(a.work / "exam_round8.pkl")
    u, sentinel = PROTO["uncertainty"], read_all(("sentinel2",))
    judges = {"sentinel2": round3.referee(p, sentinel), "own_record": p[p.y.notna()].astype({"y": int}), "landsat": round3.referee(p, read_all(("landsat_exam",)))}
    rec: dict = {"schema": "maloti.round8-exam/1", "chosen": best, "judges": {}}
    for k, q in judges.items():
        names = [OLD, NET, NEW, review.TERRAIN_RIVAL, "satellite_wide", "no_terrain_wide", "raw_forecast"]
        rec["judges"][k] = {"mornings": len(q), "snow": float(q.y.mean()), "error": {m: float(((q[m] - q.y) ** 2).mean()) for m in names}, "said": {m: float(q[m].mean()) for m in names},
                            "gain": [review.compare(q, m, r, u["bootstrap_draws"], u["seed"]) for m, r in [(NEW, OLD), (NET, OLD), *((NEW, x) for x in names[3:])]],
                            "calls": {m: review.calls(q, m) for m in (OLD, NEW)}}
    rec["conditions"] = {k: {"error": j["error"][best] < j["error"][OLD], "average": abs(j["said"][best] - j["snow"]) <= abs(j["said"][OLD] - j["snow"])}
                         for k, j in rec["judges"].items() if k != "landsat"}
    rec["passed"] = all(v for c in rec["conditions"].values() for v in c.values())
    (DATA / "round8_exam.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    for k, j in rec["judges"].items():
        print(f"\n{k}: {j['mornings']} mornings, snow {j['snow']:.4f}\n  error", {m: round(v, 5) for m, v in j["error"].items()}, "\n  said", {m: round(v, 4) for m, v in j["said"].items()})
        for g in j["gain"]:
            print(f"  {g['model']} over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
    print(rec["conditions"], "PASSED" if rec["passed"] else "NOT PASSED")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["choose", "exam"])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--exam", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    {"choose": choose, "exam": exam}[a.step](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
