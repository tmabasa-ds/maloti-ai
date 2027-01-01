"""Asked after the test of the second step, version 2, to try to break it (docs/SNOW_MAP_2_RESULTS.md). Decides nothing.

    python scripts/map/second_attack.py --work W
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fine import MODEL, TAUGHT  # noqa: E402
from run import DATA, ROOT, WINTERS  # noqa: E402
from second import LAST_AGE, LAST_ND, OLD, PICTURE_AGE, PICTURE_ND, load  # noqa: E402

from maloti import fine, looks  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

WHITE_ND = 0.4


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    u = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    (two, _), (one, _) = fine.load(MODEL, "second"), fine.load(MODEL)
    group = lambda d: np.digitize(d["x"][:, LAST_ND], PICTURE_ND) * (len(PICTURE_AGE) + 1) + np.digitize(d["x"][:, LAST_AGE], PICTURE_AGE)  # noqa: E731
    d = load(a.work, TAUGHT)
    k = d["circle"] & np.isfinite(d["x"][:, LAST_ND])
    size = (len(PICTURE_ND) + 1) * (len(PICTURE_AGE) + 1)
    table = (np.bincount(group(d)[k], d["y"][k], size) + d["y"][k].mean()) / (np.bincount(group(d)[k], minlength=size) + 1)
    d = load(a.work, WINTERS)
    looked, nd, age, y = np.isfinite(d["x"][:, LAST_ND]), d["x"][:, LAST_ND], d["x"][:, LAST_AGE], d["y"].astype(float)
    p1 = d["chance"] * one.predict_proba(d["x"][:, :OLD])[:, 1]
    p2 = d["chance"] * looks.share(one, two, d["x"])
    simple = np.where(looked, d["chance"] * table[group(d)], p1)  # the circle's chance shared out by the last clear look alone
    day = pd.DatetimeIndex(d["day"])
    week = np.asarray(day.year * 100 + day.day_of_year // 7)
    gain = pd.Series((p1 - y) ** 2 - (p2 - y) ** 2).groupby(week).sum().sort_values(ascending=False)
    dark, sure = nd < WHITE_ND, looked
    cuts = {"all": sure | ~sure, "white at the last clear look": sure & ~dark, "not white at the last clear look": sure & dark, "last clear look the day before": sure & (age == 1),
            "last clear look two days old or more": sure & (age >= 2), "last clear look four days old or more": sure & (age >= 4), "without the best three weeks": ~np.isin(week, gain.index[:3])}
    rec = {}
    for name, k in cuts.items():
        t = pd.DataFrame({"week": week[k], "y": y[k], **{n: (p[k] - y[k]) ** 2 for n, p in (("two", p2), ("one", p1), ("simple", simple))}})
        b = t.groupby("week").sum()[["two", "one", "simple"]].to_numpy()
        s = b[np.random.default_rng(u["seed"]).integers(len(b), size=(u["bootstrap_draws"], len(b)))].sum(1)
        r = {"cells": int(k.sum()), "white": int(y[k].sum()), "said_over_seen": {"two": float(p2[k].sum() / y[k].sum()), "one": float(p1[k].sum() / y[k].sum())}}
        for i, n in ((1, "one"), (2, "simple")):
            r[n] = {"removed": float(1 - b[:, 0].sum() / b[:, i].sum()), "range": [float(v) for v in np.quantile(1 - s[:, 0] / s[:, i], [0.025, 0.975])]}
        for n, p in (("two", p2), ("one", p1)):
            c = p[k] >= 0.5
            r[f"calls_{n}"] = {"right": float(y[k][c].mean()) if c.any() else None, "found": float(y[k][c].sum() / y[k].sum())}
        rec[name] = r
        print(f"{name}: {json.dumps(r, default=float)}")
    rec["taken_from_the_weeks"] = {str(w): float(v / gain.sum()) for w, v in gain.head(5).items()}
    print(rec["taken_from_the_weeks"])
    c = np.digitize(p2, np.arange(0.1, 1, 0.1))
    rec["steps"] = [{"said": float(p2[c == i].mean()), "seen": float(y[c == i].mean()), "cells": int((c == i).sum())} for i in range(10)]
    print(pd.DataFrame(rec["steps"]).round(3).to_string())
    (DATA / "map" / "second_attack.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
