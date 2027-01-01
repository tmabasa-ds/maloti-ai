"""The second step of the snow map, version 2: it also knows what the satellites last saw of each cell (docs/SNOW_MAP_2_DESIGN.md).

    python scripts/map/second.py prepare --work W --gefs-dir G --winters 2021 2022 2023 2024
    python scripts/map/second.py check --work W      2023 and 2024, each left out in turn -> data/map/second_check.json
    python scripts/map/second.py teach --work W      -> models/map/second.pkl.xz
    python scripts/map/second.py score --work W      2025 and 2026, once -> data/map/second.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fine import LOWEST_M, MODEL, ROWS, TAUGHT, seen, weather  # noqa: E402
from run import DATA, ROOT, WINTERS, everyone, readings  # noqa: E402

from maloti import fine, looks  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

KM2 = 0.25


def _look(job) -> dict:
    work, day = job
    sites, places = everyone()
    ground = fine.Ground.load()
    files = sorted((work / "viirs").glob(f"n2?_{day:%Y-%m-%d}.npz"))
    read = [t for f in files if len(t := pd.read_pickle(work / "passes" / f"{f.stem}.pkl"))]
    cells = np.flatnonzero(ground.high(LOWEST_M))
    read = pd.concat(read) if read else pd.DataFrame(columns=["site_id", "sat", "pass_utc", "cloud"])
    return looks.one_day(files, read, places, ground, cells)


def remembered(work: Path, winter: int, places: pd.DataFrame, ground: fine.Ground, cells: np.ndarray):
    """(day, what is known of each cell on the morning of that day) from 2 May to 1 October."""
    r = {d: g.set_index("site_id").reindex(places.site_id) for d, g in pd.read_pickle(work / f"read_{winter}.pkl").groupby("date")}
    days, memory = pd.date_range(f"{winter}-05-01", f"{winter}-09-30"), looks.Memory(len(cells))
    with ProcessPoolExecutor(4) as ex:
        for eve, look in zip(days, ex.map(_look, [(work, d) for d in days]), strict=True):
            memory.add(look, **{n: ground.spread(r[eve][n].to_numpy(float))[cells].astype("float32") for n in ("amount", "snow")})
            yield eve + pd.Timedelta(days=1), memory.inputs()


def prepare(a, proto) -> None:
    places, ground = everyone()[1], fine.Ground.load()
    cells = np.flatnonzero(ground.high(LOWEST_M))
    boxes = {d: c for f in ("s2_teach.npz", "s2_teach_early.npz", "s2_box.npz") for d, c in seen(a.work / f, tuple(a.winters))}
    for w in a.winters:
        file = (a.gefs_dir or DATA / "blind") / f"gefs_{w}.npz"
        wx = weather(file, places)
        if not (a.work / f"read_{w}.pkl").exists():
            readings(a.work, w).to_pickle(a.work / f"read_{w}.pkl")
        chance = a.work / f"chances_{w}.pkl"
        q = {d: g.set_index("site_id").maloti.reindex(places.site_id).to_numpy() for d, g in pd.read_pickle(chance).groupby("date")} if chance.exists() else {}
        out = {k: [] for k in ("x", "y", "circle", "chance", "day", "cell")}
        for day, known in remembered(a.work, w, places, ground, cells):
            if day in boxes and day in wx:
                s = boxes[day]
                clear, share = (v.ravel()[cells] for v in fine.around(s))
                k = np.flatnonzero(s.ravel()[cells] > 0)
                if len(k):
                    out["x"].append(np.column_stack([ground.inputs(cells[k], day, wx[day]), known[k]]))
                    out["y"].append(s.ravel()[cells[k]] == 2)
                    out["circle"].append(((clear >= 0.7) & (share >= 0.05))[k])
                    out["chance"].append((ground.spread(q[day])[cells[k]] if day in q else np.full(len(k), np.nan)).astype("float32"))
                    out["day"].append(np.full(len(k), day.to_datetime64()))
                    out["cell"].append(cells[k].astype("int32"))
        np.savez(a.work / f"second_{w}.npz", **{k: np.concatenate(v) for k, v in out.items()})
        print(w, sum(map(len, out["y"])), "cells", flush=True)


OLD = LAST_ND = looks.LAST_ND
LAST_AGE = OLD + 2
PICTURE_ND, PICTURE_AGE = np.arange(-0.6, 0.9, 0.1), np.array([1.5, 2.5, 4.5, 7.5])
LARGE_KM2 = 2000


def load(work: Path, winters) -> dict[str, np.ndarray]:
    parts = []
    for w in winters:
        with np.load(work / f"second_{w}.npz") as z:
            parts.append({k: z[k] for k in z.files})
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def _fit(d: dict, k: np.ndarray, columns: int, proto) -> HistGradientBoostingClassifier:
    k = np.flatnonzero(k)
    k = np.random.default_rng(42).permutation(k)[:ROWS]
    return HistGradientBoostingClassifier(**proto["models"]["boosting"], early_stopping=False).fit(d["x"][k, :columns], d["y"][k])


def learn(d: dict, proto) -> tuple[HistGradientBoostingClassifier, np.ndarray]:
    """Version 2, and the rival `picture`: how often a cell was white by what the last clear look saw there and how long ago, whatever the forecast."""
    looked = np.isfinite(d["x"][:, LAST_ND])
    nd, age = np.digitize(d["x"][looked, LAST_ND], PICTURE_ND), np.digitize(d["x"][looked, LAST_AGE], PICTURE_AGE)
    at, size = nd * (len(PICTURE_AGE) + 1) + age, (len(PICTURE_ND) + 1) * (len(PICTURE_AGE) + 1)
    n, white = np.bincount(at, minlength=size), np.bincount(at, d["y"][looked], size)
    return _fit(d, d["circle"] & looked, d["x"].shape[1], proto), (white + d["y"][looked].mean()) / (n + 1)


def compare(d: dict, one, two, picture: np.ndarray) -> pd.DataFrame:
    """One row a morning: squared error, expected area and calls of each map."""
    first = d["chance"] * one.predict_proba(d["x"][:, :OLD])[:, 1]
    looked = np.isfinite(d["x"][:, LAST_ND])
    second = d["chance"] * looks.share(one, two, d["x"])
    at = np.digitize(d["x"][:, LAST_ND], PICTURE_ND) * (len(PICTURE_AGE) + 1) + np.digitize(d["x"][:, LAST_AGE], PICTURE_AGE)
    last = np.where(looked, picture[at], 0.0)
    t = pd.DataFrame({"date": d["day"], "n": 1, "white": d["y"].astype(float)})
    for name, p in (("two", second), ("one", first), ("picture", last)):
        t[f"e_{name}"], t[f"said_{name}"] = (p - t.white) ** 2, p
        t[f"called_{name}"], t[f"right_{name}"] = p >= 0.5, (p >= 0.5) & d["y"]
    return t.groupby("date").sum().astype(float).reset_index()


def summary(t: pd.DataFrame, u) -> dict:
    week = t.date.dt.year * 100 + t.date.dt.day_of_year // 7
    b = t.groupby(week)[["e_two", "e_one", "e_picture"]].sum().to_numpy()
    s = b[np.random.default_rng(u["seed"]).integers(len(b), size=(u["bootstrap_draws"], len(b)))].sum(1)
    tot, large = t.drop(columns="date").sum(), t[t.white * KM2 >= LARGE_KM2]
    out = {"cells": int(tot.n), "white": int(tot.white), "days": len(t), "maps": {}, "over": {}, "large_mornings": len(large)}
    for m in ("two", "one", "picture"):
        out["maps"][m] = {"error": tot[f"e_{m}"] / tot.n, "said_over_seen": tot[f"said_{m}"] / tot.white, "right": tot[f"right_{m}"] / max(tot[f"called_{m}"], 1),
                          "found": tot[f"right_{m}"] / tot.white, "large_said_over_seen": float(large[f"said_{m}"].sum() / large.white.sum()) if len(large) else None,
                          "area_off_km2": float((t[f"said_{m}"] - t.white).abs().mean() * KM2)}
    for i, m in ((1, "one"), (2, "picture")):
        out["over"][m] = {"removed": 1 - tot.e_two / tot[f"e_{m}"], "range": [float(v) for v in np.quantile(1 - s[:, 0] / s[:, i], [0.025, 0.975])],
                          "by_winter": {str(w): float(1 - g.e_two.sum() / g[f"e_{m}"].sum()) for w, g in t.groupby(t.date.dt.year)}}
    out["large"] = [{"date": f"{r.date:%Y-%m-%d}", "seen_km2": round(r.white * KM2), **{m: round(getattr(r, f"said_{m}") * KM2) for m in ("two", "one", "picture")}}
                    for r in large.sort_values("white", ascending=False).itertuples()]
    return out


def check(a, proto) -> None:
    rec = {"schema": "maloti.snow-map-second-check/1"}
    for w in (2023, 2024):
        rest = load(a.work, [v for v in TAUGHT if v != w])
        two, picture = learn(rest, proto)
        rec[str(w)] = summary(compare(load(a.work, [w]), _fit(rest, rest["circle"], OLD, proto), two, picture), proto["uncertainty"])
    (DATA / "map" / "second_check.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def teach(a, proto) -> None:
    d = load(a.work, TAUGHT)
    two, picture = learn(d, proto)
    with lzma.open(MODEL / "second.pkl.xz", "wb") as f:
        pickle.dump(two, f, protocol=5)
    k = d["circle"] & np.isfinite(d["x"][:, LAST_ND])
    (MODEL / "second.json").write_text(json.dumps({"schema": "maloti.snow-map-second/1", "sha256": hashlib.sha256((MODEL / "second.pkl.xz").read_bytes()).hexdigest(),
                                                   "from": str(d["day"][k].min())[:10], "to": str(d["day"][k].max())[:10],
                                                   "cells": int(k.sum()), "picture": [round(float(v), 5) for v in picture]}, indent=1) + "\n")
    print(int(k.sum()), "cells taught")


def score(a, proto) -> None:
    (two, about), (one, _) = fine.load(MODEL, "second"), fine.load(MODEL)
    t = pd.concat([compare(load(a.work, [w]), one, two, np.array(about["picture"])) for w in WINTERS], ignore_index=True)
    t.to_pickle(a.work / "second_days.pkl")
    rec = {"schema": "maloti.snow-map-second-score/1", **summary(t, proto["uncertainty"])}
    m, off = rec["maps"], lambda v: abs(np.log(v["large_said_over_seen"]))
    rec["rules"] = {"less_error_than_version_1": bool(rec["over"]["one"]["range"][0] > 0 and min(rec["over"]["one"]["by_winter"].values()) > 0),
                    "less_error_than_the_last_picture": bool(rec["over"]["picture"]["range"][0] > 0), "level": bool(0.8 <= m["two"]["said_over_seen"] <= 1.25),
                    "large_storms": bool(off(m["two"]) < off(m["one"]) and m["two"]["area_off_km2"] <= m["one"]["area_off_km2"])}
    rec["used"] = all(rec["rules"].values())
    (DATA / "map" / "second.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["prepare", "check", "teach", "score"])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--gefs-dir", type=Path)
    ap.add_argument("--winters", type=int, nargs="+", default=list(TAUGHT))
    a = ap.parse_args(argv)
    {"prepare": prepare, "check": check, "teach": teach, "score": score}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
