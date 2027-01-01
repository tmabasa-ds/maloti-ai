"""Part 2 of docs/SNOW_MAP_DESIGN.md: which 500 m cells of a snowy circle hold the snow.

    python scripts/map/fine.py teach --work W --gefs-dir G    taught by Sentinel-2, 2021 to 2024 -> models/map/fine.pkl.xz
    python scripts/map/fine.py score --work W                 2025 and 2026, once -> data/map/fine.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import DATA, ROOT, WINTERS, everyone  # noqa: E402

from maloti import blind, fine, mountain  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

TAUGHT = (2021, 2022, 2023, 2024)
MODEL = ROOT / "models" / "map"
ROWS, LOWEST_M, BAND_M = 1_500_000, 1800.0, 100


def weather(gefs: Path, places: pd.DataFrame, lead: int = 1, far: Path | None = None) -> dict[pd.Timestamp, np.ndarray]:
    oro = pd.read_csv(DATA / "practice" / "gefs_orography.csv", index_col=0).to_numpy()
    w = mountain.season_features(gefs, places, oro, lead, far)
    return {d: g.set_index("site_id").loc[places.site_id, fine.WEATHER].to_numpy("float32") for d, g in w.groupby("date")}


def seen(box: Path, winters: tuple) -> list[tuple[pd.Timestamp, np.ndarray]]:
    with np.load(box) as z:
        return [(pd.Timestamp(str(d)), c) for d, c in zip(z["dates"], z["cells"], strict=True) if int(d[:4]) in winters]


def teach(a, proto) -> None:
    places, ground, rng = everyone()[1], fine.Ground.load(), np.random.default_rng(42)
    x, y = [], []
    boxes = [b for f in ("s2_teach.npz", "s2_teach_early.npz") for b in seen(a.work / f, TAUGHT)]
    for w in TAUGHT:
        wx = weather(a.gefs_dir / f"gefs_{w}.npz", places)
        for day, cells in boxes:
            if day.year == w and day in wx:
                clear, share = fine.around(cells)
                k = np.flatnonzero(((cells > 0) & (clear >= 0.7) & (share >= 0.05)).ravel() & ground.high(LOWEST_M))
                if len(k):
                    x.append(ground.inputs(k, day, wx[day]))
                    y.append(cells.ravel()[k] == 2)
    x, y = np.concatenate(x), np.concatenate(y)
    print(len(y), "cells in snowy circles,", f"{y.mean():.1%} white", flush=True)
    pick = rng.choice(len(y), min(ROWS, len(y)), replace=False)
    model = HistGradientBoostingClassifier(**proto["models"]["boosting"], early_stopping=False).fit(x[pick], y[pick])
    band = (x[:, 0] // BAND_M).astype(int)
    by = pd.Series(y).groupby(band).mean()
    MODEL.mkdir(parents=True, exist_ok=True)
    with lzma.open(MODEL / "fine.pkl.xz", "wb") as f:
        pickle.dump(model, f, protocol=5)
    (MODEL / "fine.json").write_text(json.dumps({"schema": "maloti.snow-map-fine/1", "sha256": hashlib.sha256((MODEL / "fine.pkl.xz").read_bytes()).hexdigest(), "winters": TAUGHT,
                                                 "cells": len(y), "flat": float(y.mean()), "by_height": {int(k * BAND_M): float(v) for k, v in by.items()}}, indent=1) + "\n")


def score(a, proto) -> None:
    places, ground = everyone()[1], fine.Ground.load()
    model, about = fine.load(MODEL)
    q = pd.concat([pd.read_pickle(a.work / f"chances_{w}.pkl") for w in WINTERS])
    days = {d: g.set_index("site_id").loc[places.site_id, "maloti"].to_numpy() for d, g in q[q.site_id.isin(places.site_id)].groupby("date")}
    heights = pd.Series({int(k): v for k, v in about["by_height"].items()})
    parts, high = [], ground.high(LOWEST_M)
    for w in WINTERS:
        wx = weather(DATA / "blind" / f"gefs_{w}.npz", places)
        for day, cells in seen(a.work / "s2_box.npz", (w,)):
            if day in days and day in wx:
                k = np.flatnonzero((cells.ravel() > 0) & high)
                if len(k):
                    c = ground.spread(days[day])[k]
                    x = ground.inputs(k, day, wx[day])
                    share = heights.reindex((x[:, 0] // BAND_M).astype(int) * BAND_M, method="nearest").to_numpy()
                    t = pd.DataFrame({"y": cells.ravel()[k] == 2, blind.MODEL: c * model.predict_proba(x)[:, 1], "flat": c * about["flat"], "height": c * share})
                    e = {n: float(((t[n] - t.y) ** 2).sum()) for n in (blind.MODEL, "flat", "height")}
                    parts.append({"date": day, "n": len(t), "snowy": int(t.y.sum()), **e, **{f"said_{n}": float(t[n].sum()) for n in e},
                                  "called": int((t[blind.MODEL] >= 0.5).sum()), "right": int(((t[blind.MODEL] >= 0.5) & t.y).sum())})
    d = pd.DataFrame(parts)
    d["week"] = d.date.dt.year * 100 + d.date.dt.day_of_year // 7
    b = d.groupby("week")[["n", blind.MODEL, "flat", "height"]].sum().to_numpy(float)
    u = proto["uncertainty"]
    s = b[np.random.default_rng(u["seed"]).integers(len(b), size=(u["bootstrap_draws"], len(b)))].sum(1)
    tot = d.drop(columns=["date", "week"]).sum()
    rec = {"schema": "maloti.snow-map-fine-score/1", "cells": int(tot.n), "snowy": int(tot.snowy), "days": len(d), "seen": tot.snowy / tot.n,
           "said": {n: tot[f"said_{n}"] / tot.n for n in (blind.MODEL, "flat", "height")},
           "error": {n: tot[n] / tot.n for n in (blind.MODEL, "flat", "height")}, "right": tot.right / tot.called, "caught": tot.right / tot.snowy,
           "over": {n: {"removed": 1 - tot[blind.MODEL] / tot[n], "range": [float(v) for v in np.quantile(1 - s[:, 1] / s[:, i], [0.025, 0.975])]} for i, n in ((2, "flat"), (3, "height"))}}
    ratio = rec["said"][blind.MODEL] / rec["seen"]
    rec["used"] = bool(all(v["range"][0] > 0 for v in rec["over"].values()) and 0.8 <= ratio <= 1.25)
    (DATA / "map" / "fine.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["teach", "score"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--gefs-dir", type=Path)
    a = ap.parse_args(argv)
    {"teach": teach, "score": score}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
