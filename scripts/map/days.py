"""The snow map two and three days ahead (docs/SNOW_MAP_DAYS_DESIGN.md). Lead L means NOAA's run of 00 UTC on day D-L and satellite images up to
the afternoon of that day, for the morning of day D.

    python scripts/map/days.py circles --lead 2 --work W --gefs-dir G --far F     teach the circles on 2014 to 2024 -> models/map/circles_2.pkl.xz
    python scripts/map/days.py chances --lead 2 --work W --gefs-dir G --far F --winters 2023 2024
    python scripts/map/days.py squares --lead 2 --work W --gefs-dir G --far F     teach the 500 m squares -> models/map/squares_2.pkl.xz
    python scripts/map/days.py score --work W --far F                            2025 and 2026, once -> data/map/days.json

G holds gefs_YYYY.npz, F gefs_far_YYYY.npz (scripts/data/gefs_near.py), W the work folder of run.py and second.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import lzma
import os
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "data")]
import gefs_near  # noqa: E402, F401  (the far files stop at hour 78)
import second  # noqa: E402
from fine import LOWEST_M, MODEL, TAUGHT, seen, weather  # noqa: E402
from round7_run import Data  # noqa: E402
from run import CHUNK, DATA, ROOT, WINTERS, everyone  # noqa: E402
from score import NEW_KM, seen_at  # noqa: E402

from maloti import blind, everywhere, fine, live, looks, mountain, review, round7, round8  # noqa: E402
from maloti.protocol import Protocol, load_protocol  # noqa: E402

LEADS = (2, 3)
CIRCLES_TAUGHT = (*range(2014, 2020), 2021, 2022, 2023, 2024)
RIVALS = ["noaa", "satellite"]
COLUMNS = {"maloti": round8.EYES, "noaa": review.RIVAL_COLUMNS[review.TERRAIN_RIVAL], "satellite": round8.SATELLITE}


def plan(proto: Protocol, lead: int) -> Protocol:
    """The live run's protocol, where images come up to the day of the run, with that lead."""
    raw = json.loads(json.dumps(review.late(proto, -1).raw))
    raw["forecast"]["lead_days_primary"] = lead
    return Protocol(raw=raw)


def store(model, name: str, about: dict) -> None:
    file = MODEL / f"{name}.pkl.xz"
    with lzma.open(file, "wb") as f:
        pickle.dump(model, f, protocol=5)
    (MODEL / f"{name}.json").write_text(json.dumps({"schema": "maloti.snow-map-days/1", "sha256": hashlib.sha256(file.read_bytes()).hexdigest(), **about}, indent=1) + "\n")


def noaa_of(a, winter: int) -> tuple[Path, Path]:
    return (DATA / "blind" if winter in WINTERS else a.gefs_dir) / f"gefs_{winter}.npz", a.far / f"gefs_far_{winter}.npz"


def circles(a, proto) -> None:
    p, sites = plan(proto, a.lead), pd.read_csv(DATA / "practice" / "sites.csv")
    oro = pd.read_csv(DATA / "practice" / "gefs_orography.csv", index_col=0).to_numpy()
    wx = pd.concat([mountain.season_features(near, sites, oro, a.lead, far) for near, far in (noaa_of(a, w) for w in CIRCLES_TAUGHT)], ignore_index=True)
    data = Data("", p, max(CIRCLES_TAUGHT), max(CIRCLES_TAUGHT), wx)
    t, _ = data.table(None, sorted({c for v in COLUMNS.values() for c in v}))
    known = t[t.y.notna()]
    cover = {n: (c, [round7.build(n, p).fit(known[c], known.y.astype(int))]) for n, c in COLUMNS.items()}
    store(cover, f"circles_{a.lead}", {"winters": sorted({int(w) for w in known.winter}), "mornings": len(known)})
    print("circles", a.lead, len(known), "mornings taught", flush=True)


_held: dict = {}


def _load(a, winter: int) -> None:
    t, (sites, places) = live.load(ROOT / "models" / "live")[0], everyone()
    near, far = noaa_of(a, winter)
    t = live.Taught(t.reader, t.reader_inputs, fine.load(MODEL, f"circles_{a.lead}")[0], {}, plan(t_proto(), a.lead))
    _held.update(t=t, read=pd.read_pickle(a.work / f"read_{winter}.pkl"), sites=sites, places=places, near=near, far=far, lead=a.lead,
                 grounds={"noaa": pd.read_csv(DATA / "practice" / "gefs_orography.csv", index_col=0).to_numpy()})


def t_proto() -> Protocol:
    return load_protocol(ROOT / "protocol" / "protocol.json")


def _chunk(k: int) -> pd.DataFrame:
    h = _held
    p = h["sites"] if k < 0 else h["places"].iloc[k * CHUNK:(k + 1) * CHUNK]
    q = everywhere.chances(h["t"], p, h["sites"], h["read"], h["near"], h["grounds"], None, h["lead"], h["far"])
    return q.astype({c: "float32" for c in q.select_dtypes("float64")})


def chances(a, proto) -> None:
    n = -(-len(everyone()[1]) // CHUNK)
    for w in a.winters:
        with ProcessPoolExecutor(os.cpu_count(), initializer=_load, initargs=(a, w)) as ex:
            got = list(ex.map(_chunk, range(-1, n)))
        pd.concat(got, ignore_index=True).to_pickle(a.work / f"chances{a.lead}_{w}.pkl")
        print("chances", a.lead, w, sum(map(len, got)), "rows", flush=True)


def table(a, winter: int) -> dict[str, np.ndarray]:
    """What second.py `prepare` makes, at this lead: every clear square of the winter, with what was known `lead` days before."""
    places, ground = everyone()[1], fine.Ground.load()
    cells = np.flatnonzero(ground.high(LOWEST_M))
    boxes = {d: c for f in ("s2_teach.npz", "s2_teach_early.npz", "s2_box.npz") for d, c in seen(a.work / f, (winter,))}
    near, far = noaa_of(a, winter)
    wx = weather(near, places, a.lead, far)
    file = a.work / f"chances{a.lead}_{winter}.pkl"
    q = {d: g.set_index("site_id").maloti.reindex(places.site_id).to_numpy() for d, g in pd.read_pickle(file).groupby("date")} if file.exists() else {}
    out = {k: [] for k in ("x", "y", "circle", "chance", "day", "cell")}
    for after, known in second.remembered(a.work, winter, places, ground, cells):
        day = after + pd.Timedelta(days=a.lead - 1)  # `known` holds the looks up to the day before `after`, which is the day of the run
        if day not in boxes or day not in wx or (q and day not in q):
            continue
        s = boxes[day]
        clear, share = (v.ravel()[cells] for v in fine.around(s))
        k = np.flatnonzero(s.ravel()[cells] > 0)
        if len(k):
            out["x"].append(np.column_stack([ground.inputs(cells[k], day, wx[day]), known[k]]))
            out["y"].append(s.ravel()[cells[k]] == 2)
            out["circle"].append(((clear >= 0.7) & (share >= 0.05))[k])
            out["chance"].append((ground.spread(q[day])[cells[k]] if q else np.full(len(k), np.nan)).astype("float32"))
            out["cell"].append(cells[k])
            out["day"].append(np.full(len(k), day.to_datetime64()))
    return {k: np.concatenate(v) for k, v in out.items()}


def squares(a, proto) -> None:
    parts = [table(a, w) for w in TAUGHT if w > 2021]
    d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    looked = np.isfinite(d["x"][:, looks.LAST_ND])
    two, picture = second.learn(d, proto)
    one = second._fit(d, d["circle"], looks.LAST_ND, proto)  # for a square without a clear look yet
    store((one, two), f"squares_{a.lead}", {"cells": int((d["circle"] & looked).sum()), "flat": float(d["y"][d["circle"]].mean()), "picture": [round(float(v), 5) for v in picture]})
    print("squares", a.lead, int((d["circle"] & looked).sum()), "cells taught", flush=True)


def by_morning(d: dict, pair, about: dict) -> pd.DataFrame:
    """One row a morning. `one` here is the circle's chance times one number for every square."""
    looked = np.isfinite(d["x"][:, looks.LAST_ND])
    at = np.digitize(d["x"][:, looks.LAST_ND], second.PICTURE_ND) * (len(second.PICTURE_AGE) + 1) + np.digitize(d["x"][:, second.LAST_AGE], second.PICTURE_AGE)
    maps = {"two": d["chance"] * looks.share(*pair, d["x"]), "one": d["chance"] * about["flat"], "picture": np.where(looked, np.array(about["picture"])[at], 0.0)}
    t = pd.DataFrame({"date": d["day"], "n": 1, "white": d["y"].astype(float)})
    for n, p in maps.items():
        t[f"e_{n}"], t[f"said_{n}"], t[f"called_{n}"], t[f"right_{n}"] = (p - t.white) ** 2, p, p >= 0.5, (p >= 0.5) & d["y"]
    return t.groupby("date").sum().astype(float).reset_index()


def score(a, proto) -> None:
    u, places = proto["uncertainty"], everyone()[1]
    truth = seen_at(places, a.work / "s2_box.npz")
    rec: dict = {"schema": "maloti.snow-map-days/1", "leads": {}}
    for lead in LEADS:
        a.lead = lead
        q = pd.concat([pd.read_pickle(a.work / f"chances{lead}_{w}.pkl") for w in WINTERS], ignore_index=True)
        p = q.merge(truth, on=["site_id", "date"], validate="1:1").rename(columns={"maloti": blind.MODEL}).assign(winter=lambda f: f.date.dt.year)
        p = p.merge(places[["site_id", "elevation_m", "site_km"]], on="site_id")
        p = p[(p.site_km >= NEW_KM) & (p.elevation_m >= LOWEST_M)]
        p.to_pickle(a.work / f"judged{lead}.pkl")
        j = blind.judge(p, RIVALS, u)
        pair, about = fine.load(MODEL, f"squares_{lead}")
        t = pd.concat([by_morning(table(a, w), pair, about) for w in WINTERS], ignore_index=True)
        t.to_pickle(a.work / f"squares{lead}.pkl")
        s = second.summary(t, u)
        calls, m = j["calls"][blind.MODEL], s["maps"]["two"]
        rules = {"places_less_error": all(v["difference_95pct"][0] > 0 for v in j["over"].values()), "places_calls": bool(calls["right"] >= 0.7 and calls["caught"] >= 0.5),
                 "places_level": bool(0.8 <= j["said"][blind.MODEL] / j["seen"] <= 1.25), "squares_less_error": all(v["range"][0] > 0 for v in s["over"].values()),
                 "squares_level": bool(0.8 <= m["said_over_seen"] <= 1.25), "squares_right": bool(m["right"] >= 0.7)}
        rec["leads"][str(lead)] = {"places": j, "squares": s, "rules": rules, "passed": all(rules.values())}
        print(lead, json.dumps({"mornings": j["mornings"], "snowy": j["snowy"], "seen": j["seen"], "said": j["said"], "calls": j["calls"],
                                "over": {r: [v["removed"], v["removed_95pct"]] for r, v in j["over"].items()}, "squares": s, "rules": rules}, indent=1), flush=True)
    rec["shown"] = [n for n in LEADS if all(rec["leads"][str(k)]["passed"] for k in LEADS if k <= n)]
    (DATA / "map" / "days.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("SHOWN:", rec["shown"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["circles", "chances", "squares", "score"])
    ap.add_argument("--lead", type=int, choices=LEADS)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--gefs-dir", type=Path)
    ap.add_argument("--far", type=Path, required=True)
    ap.add_argument("--winters", type=int, nargs="+", default=list(WINTERS))
    a = ap.parse_args(argv)
    np.random.seed(0)
    {"circles": circles, "chances": chances, "squares": squares, "score": score}[a.step](a, t_proto())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
