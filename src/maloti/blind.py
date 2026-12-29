"""The blind test on the winters 2025 and 2026, as docs/BLIND_TEST.md says. The models are fitted once on 2000 to 2024 and stored with
their fingerprint before any image of the test winters is opened; after that this code only reads them."""
from __future__ import annotations

import copy
import hashlib
import json
import lzma
import os
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ecmwf_rival, live, practice, review, round3, round4, round5, round6, round7, snowfall, snowfall2
from maloti.protocol import Protocol
from maloti.round4 import CLOUDY, KEY, SNOW
from maloti.schemas import ContractError

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "models" / "blind"
LAST_TAUGHT, WINTERS = 2024, (2025, 2026)
MODEL, NOAA, SATELLITE, NO_TERRAIN, AS_IT_COMES = "alike", review.TERRAIN_RIVAL, "satellite_wide", "no_terrain_wide", "raw_forecast"
PASS_RIVALS = (NOAA, SATELLITE)
COLUMNS = {MODEL: round7.CANDIDATES[MODEL], **round7.rivals(MODEL), **review.RIVAL_COLUMNS, AS_IT_COMES: practice.MODELS[AS_IT_COMES]}
SNOWY_NEEDED, DAYS_NEEDED = 100, 10


@dataclass
class Taught:
    reader: tuple  # (what the view was, share of ground under snow)
    reader_inputs: list[str]
    models: dict  # name: (inputs, fitted model)
    last: int


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(t: Taught, folder: Path, about: dict) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    with lzma.open(folder / "model.pkl.xz", "wb") as f:
        pickle.dump(t, f, protocol=5)
    about = {"schema": "maloti.blind-model/1", "sha256": sha256(folder / "model.pkl.xz"), "winters_to": t.last, **about}
    (folder / "model.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")
    return about


def load(folder: Path = FROZEN) -> Taught:
    """Never opens a model file whose fingerprint is not the one on record."""
    if sha256(folder / "model.pkl.xz") != json.loads((folder / "model.json").read_text(encoding="utf-8"))["sha256"]:
        raise ContractError("The model file is not the one on record")
    with lzma.open(folder / "model.pkl.xz", "rb") as f:
        return pickle.load(f)


def may_read(year: int) -> bool:
    """Images of a test winter may be read only by the one planned run (MALOTI_BLIND_TEST=open), and only once the models are frozen."""
    if year < min(WINTERS):
        return True
    if year not in WINTERS or os.environ.get("MALOTI_BLIND_TEST") != "open" or not (FROZEN / "model.json").exists():
        return False
    return sha256(FROZEN / "model.pkl.xz") == json.loads((FROZEN / "model.json").read_text(encoding="utf-8"))["sha256"]


def opened(proto: Protocol) -> Protocol:
    """The same plan with the seal on the test winters lifted. Used to score them, never to fit."""
    raw = copy.deepcopy(proto.raw)
    for s in raw["splits"]["stages"]:
        s["test_year"] += 1000
    return Protocol(raw=raw)


def teach(t: pd.DataFrame, readers: round5.Readers, proto: Protocol, last: int) -> Taught:
    """`t` is the development table with each winter read by a reader that did not see it."""
    fit = t[t.y.notna()]
    if fit.winter.max() > last or last > LAST_TAUGHT or max(readers.known) > last:
        raise ContractError("A later winter must not teach")
    build = lambda n: practice.build(n, proto) if n == AS_IT_COMES else round7.build(n, proto)  # noqa: E731
    models = {n: (c, build(n).fit(fit[c], fit.y.astype(int))) for n, c in COLUMNS.items()}
    return Taught((readers._model(frozenset()), readers._amount(frozenset())), readers.inputs, models, last)


def read(t: Taught, day: pd.DataFrame) -> pd.DataFrame:
    p = t.reader[0].predict_proba(day[t.reader_inputs])
    r = day[KEY].assign(cloud=p[:, CLOUDY], snow=p[:, SNOW] / np.maximum(1 - p[:, CLOUDY], 1e-9), amount=np.clip(t.reader[1].predict(day[t.reader_inputs]), 0, 1))
    return r.assign(y=np.where(r.cloud >= 0.5, np.nan, (r.snow >= 0.5).astype(float)))


def chances(t: Taught, weather: pd.DataFrame, modis: dict[str, pd.DataFrame], sites: pd.DataFrame, proto: Protocol) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per site and morning that has a Terra map and a forecast, with every model's chance and our own record as `y`; and the readings.
    `modis` holds labels_terra, labels_aqua, raw_terra and raw_aqua for the same winters as `weather`."""
    if weather.date.dt.year.min() <= t.last:
        raise ContractError("A winter that taught the models must not be scored")
    plan = opened(proto)
    d = round3.table(sites, modis["labels_terra"], weather, plan, "wide", modis["labels_aqua"])
    r = read(t, round4.measured(modis["labels_terra"], modis["labels_aqua"], modis["raw_terra"], modis["raw_aqua"], 9999))
    q = round5.with_amount(round4.with_reading(d, r, sites, plan), r, weather, sites, plan)
    q = round7.with_more(round6.with_days(q, r, plan), r, round7.past_days(weather), sites, plan)
    q = q.astype({c: "float32" for c in q.select_dtypes("float64") if c != "y"})
    return q[[*KEY, "winter", "elevation_m", "y"]].assign(**{n: m.predict_proba(q[c])[:, 1] for n, (c, m) in t.models.items()}), r


def versus(p: pd.DataFrame, against: str, draws: int, seed: int) -> dict:
    """The rival's Brier error minus ours. The range draws whole weeks, all sites together, across the winters."""
    e = pd.DataFrame({"winter": p.winter, "week": p.date.dt.day_of_year // 7, "a": (p[against] - p.y) ** 2, "m": (p[MODEL] - p.y) ** 2, "n": 1})
    b = e.groupby(["winter", "week"])[["a", "m", "n"]].sum().to_numpy()
    s = b[np.random.default_rng(seed).integers(len(b), size=(draws, len(b)))].sum(axis=1)
    a, m, n = b.sum(axis=0)
    q = lambda v: [float(x) for x in np.quantile(v, [0.025, 0.975])]  # noqa: E731
    return {"difference": float((a - m) / n), "difference_95pct": q((s[:, 0] - s[:, 1]) / s[:, 2]), "removed": float(1 - m / a), "removed_95pct": q(1 - s[:, 1] / s[:, 0]), "weeks": len(b)}


def judge(p: pd.DataFrame, rivals: list[str], u: dict) -> dict:
    p = p.reset_index(drop=True)
    snowy = p[p.y == 1]
    names = [MODEL, *rivals]
    return {"mornings": len(p), "snowy": len(snowy), "snowy_days": int(snowy.date.nunique()), "seen": float(p.y.mean()), "said": {n: float(p[n].mean()) for n in names},
            "error": {n: float(((p[n] - p.y) ** 2).mean()) for n in names}, "calls": {n: review.calls(p, n) for n in names},
            "over": {r: versus(p, r, u["bootstrap_draws"], u["seed"]) for r in rivals},
            "by_winter": {int(w): {"mornings": len(g), "snowy": int(g.y.sum()), "removed": {r: float(1 - ((g[MODEL] - g.y) ** 2).sum() / ((g[r] - g.y) ** 2).sum()) for r in rivals}}
                          for w, g in p.groupby("winter")}}


def verdict(own: dict, sentinel: dict) -> str:
    if any(j["snowy"] < SNOWY_NEEDED or j["snowy_days"] < DAYS_NEEDED for j in (own, sentinel)):
        return "cannot decide"
    ranges = [j["over"][r]["difference_95pct"] for j in (own, sentinel) for r in PASS_RIVALS]
    if all(low > 0 for low, _ in ranges):
        return "passed"
    return "failed" if any(high < 0 for _, high in ranges) else "not shown"


def agencies(t: live.Taught, weather: pd.DataFrame, ecmwf: dict[str, dict], sites: pd.DataFrame, grounds: dict[str, np.ndarray]) -> pd.DataFrame:
    """ECMWF's chances of lying snow, and every daily snowfall number, from the models frozen for the live winter of 2027."""
    day = {"noaa": snowfall2.ready(snowfall.daily(weather, sites)), **{s: snowfall2.ready(ecmwf_rival.features(f, grounds[s], sites)) for s, f in ecmwf.items()}}
    both = set.intersection(*(set(d.date) for d in day.values()))
    day = {s: d[d.date.isin(both)].sort_values(KEY, ignore_index=True) for s, d in day.items()}
    if any(not d[KEY].equals(day["noaa"][KEY]) for d in day.values()):
        raise ContractError("Rows are out of step")
    out = {s: np.mean([m.predict_proba(day[s][t.cover[s][0]])[:, 1] for m in t.cover[s][1]], axis=0) for s in ecmwf}
    out |= {f"part_{p}": m.fell(day[live.PART_READS[p]]) for p, m in t.fell.items()}
    for s, d in day.items():
        out |= {f"amount_{s}": d.amount.to_numpy(), f"melt_{s}": d["melt"].to_numpy()}
    return day["noaa"][KEY].assign(**out)
