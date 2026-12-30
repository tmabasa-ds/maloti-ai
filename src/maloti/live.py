"""The live winter of 2027 (docs/LIVE_2027_DESIGN.md): which days it may touch, one afternoon's chances for the next morning from stored
inputs, and the scoring of published days. Nothing here reads the network."""
from __future__ import annotations

import hashlib
import json
import lzma
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ecmwf_rival, mountain, review, round7, round8, snowfall, snowfall2, snowfall3
from maloti.protocol import Protocol
from maloti.schemas import ContractError

KEY = ["site_id", "date"]
FIRST_DAY, FIRST_SCORED, LAST_SCORED = pd.Timestamp("2026-12-15"), pd.Timestamp("2027-05-01"), pd.Timestamp("2027-09-30")
DEADLINE = pd.Timedelta(hours=-4)  # 20:00 UTC on the day before
SATS = ("n20", "n21")  # Suomi NPP stopped on 2 November 2026
SOURCES = ("noaa", "ecmwf", "ecmwf_ens")
COVER = ("maloti", "noaa", "ecmwf", "ecmwf_ens", "both", "satellite")
FELL = {"maloti": ("noaa", "taught"), "noaa": ("noaa",), "ecmwf_own": ("ecmwf_own",), "ecmwf_ens_own": ("ecmwf_ens_own",), "ecmwf_taught": ("taught",), "ecmwf_ens_taught": ("ecmwf_ens_taught",)}
PART_READS = {"noaa": "noaa", "taught": "ecmwf", "ecmwf_own": "ecmwf", "ecmwf_ens_own": "ecmwf_ens", "ecmwf_ens_taught": "ecmwf_ens"}
ECMWF_COVER, ECMWF_FELL = ("ecmwf", "ecmwf_ens"), ("ecmwf_own", "ecmwf_ens_own", "ecmwf_taught", "ecmwf_ens_taught")
# Version 3 of the snowfall model, live since 30 December 2026. part: (forecast read, air read, version 2's part that stands in on a day without upper air)
PARTS3 = {"noaa3": ("noaa", "noaa", "noaa"), "ecmwf3": ("ecmwf", "ecmwf", "taught"), "ens3": ("ecmwf_ens", "ecmwf", "ecmwf_ens_taught")}
FELL3 = {"maloti": ("noaa3", "ecmwf3"), "ecmwf3": ("ecmwf3",), "ecmwf_ens3": ("ens3",)}
STANDS_IN = {"maloti": "version2", "ecmwf3": "ecmwf_taught", "ecmwf_ens3": "ecmwf_ens_taught"}
ALL_FELL, ALL_ECMWF_FELL = (*FELL, "version2", "ecmwf3", "ecmwf_ens3"), (*ECMWF_FELL, "ecmwf3", "ecmwf_ens3")
CLEAR_SHARE, SNOW_SHARE = 0.7, 0.05


def check_day(day: pd.Timestamp) -> pd.Timestamp:
    """The test winters end long before the first day this run may read or forecast."""
    day = pd.Timestamp(day)
    if day < FIRST_DAY or day > LAST_SCORED:
        raise ContractError(f"{day:%Y-%m-%d} is outside the live run")
    return day


def kind(day: pd.Timestamp) -> str:
    return "live" if FIRST_SCORED <= day <= LAST_SCORED else "rehearsal"


def first_run(day: pd.Timestamp) -> pd.Timestamp:
    """The first forecast run behind day `day`: 30 April in the season, as in every winter the models learned from. A rehearsal starts at
    the first rehearsal day or the new year."""
    start = pd.Timestamp(day.year, 5, 1) if day.month >= 5 and day.year >= 2027 else max(FIRST_DAY, pd.Timestamp(day.year, 1, 1))
    return start - pd.Timedelta(days=1) if start > FIRST_DAY else FIRST_DAY


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass
class Taught:
    """Everything learned. `cover` holds name: (inputs, models whose chances are averaged)."""
    reader: tuple
    reader_inputs: list[str]
    cover: dict
    fell: dict
    proto: Protocol  # images may come from the day before the morning

    def second_step(self) -> dict:
        return {n: [float(v) for v in m.g] for n, m in self.fell.items()}


def save(t: Taught, folder: Path, about: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with lzma.open(folder / "model.pkl.xz", "wb") as f:
        pickle.dump(t, f, protocol=5)
    about = {"schema": "maloti.live-model/1", "sha256": sha256(folder / "model.pkl.xz"), **about, "second_step": t.second_step()}
    (folder / "model.json").write_text(json.dumps(about, indent=1) + "\n", encoding="utf-8")


def load(folder: Path) -> tuple[Taught, dict]:
    """The models and what is on record about them. Never opens a file whose fingerprint is not the one on record."""
    about = json.loads((folder / "model.json").read_text(encoding="utf-8"))
    if sha256(folder / "model.pkl.xz") != about["sha256"]:
        raise ContractError("The model file is not the one on record")
    with lzma.open(folder / "model.pkl.xz", "rb") as f:
        return pickle.load(f), about


def chances(t: Taught, day: pd.Timestamp, noaa: Path, ecmwf: dict[str, dict], passes: pd.DataFrame, sites: pd.DataFrame, grounds: dict[str, np.ndarray],
            steps3: dict | None = None, upper_air: dict[str, np.ndarray] | None = None) -> pd.DataFrame:
    """One row per site for the morning of `day`. `noaa` is a file as gefs writes it and `ecmwf` holds {runs, precip, temp}, both with one run
    a day up to the day before. `passes` are the VIIRS measurements up to then. Columns: cover_*, fell_*, amount_*, melt_*.
    `steps3` are version 3's parts and `upper_air` the last run's [field, level, step, lat, lon] as in `providers.upper`. Without them the
    snowfall chances are version 2's."""
    weather = mountain.season_features(noaa, sites, grounds["noaa"])
    eve = day - pd.Timedelta(days=1)
    for name, last in (("noaa", weather.date.max()), *((s, f["runs"].max() + pd.Timedelta(days=1)) for s, f in ecmwf.items())):
        if last != day:
            raise ContractError(f"The {name} runs do not end on the day before")
    if len(passes) and pd.to_datetime(passes.date).max() > eve:
        raise ContractError("An image from the morning itself must not be used")
    days = pd.date_range(weather.date.min(), day)
    seen = passes.assign(date=pd.to_datetime(passes.date)) if len(passes) else None
    seen = seen[seen.date >= days[0]] if seen is not None else None
    ids = sorted(sites.site_id)
    if seen is None or seen.empty:
        read = pd.DataFrame({"site_id": np.repeat(ids, len(days)), "date": np.tile(days, len(ids)), "cloud": np.nan, "snow": np.nan, "amount": np.nan, "y": np.nan})
    else:
        read = round8.by_day(round8.measure(t.reader, seen, t.reader_inputs), ids, days)
    needed = sorted({c for n in ("maloti", "noaa", "satellite") for c in t.cover[n][0]})
    at = round8.inputs(round8.first_rows(weather, sites), read, weather, round7.past_days(weather), sites, t.proto, needed)
    full = snowfall2.ready(snowfall.daily(weather, sites))
    plain = {s: snowfall2.ready(ecmwf_rival.features(f, grounds[s], sites)) for s, f in ecmwf.items()}
    today = {"noaa": full, **plain}
    today = {s: d[d.date == day].sort_values("site_id", ignore_index=True) for s, d in today.items()}
    at = at[at.date == day].sort_values("site_id", ignore_index=True)
    if not len(at) == len(sites) == at.site_id.nunique() or any(not d.site_id.equals(at.site_id) for d in today.values()):
        raise ContractError("A site is missing")
    out = {}
    for n, (columns, models) in t.cover.items():
        x = (today[n] if n in today and n != "noaa" else at)[columns]
        out[f"cover_{n}"] = np.mean([m.predict_proba(x)[:, 1] for m in models], axis=0)
    out["cover_both"] = (out["cover_noaa"] + out["cover_ecmwf_ens"]) / 2
    parts = {p: m.fell(today[PART_READS[p]]) for p, m in t.fell.items()}
    out |= {f"fell_{n}": parts_mean(parts, ps) for n, ps in FELL.items()} | {f"fellpart_{p}": v for p, v in parts.items()}
    if steps3 and upper_air:
        out |= fell3(steps3, day, today, upper_air, sites, grounds["noaa"], out["fell_maloti"])
    for s, d in today.items():
        out |= {f"amount_{s}": d.amount, f"melt_{s}": d["melt"]}
    q = pd.DataFrame({"site_id": at.site_id, "date": day, **out})
    if q.isna().any().any() or not q[[c for c in q if c.startswith(("cover", "fell"))]].stack().between(0, 1).all():
        raise ContractError("A chance is missing or impossible")
    return q


def parts_mean(parts: dict, names: tuple) -> np.ndarray:
    return np.mean([np.asarray(parts[p]) for p in names], axis=0)


def fell3(steps3: dict, day: pd.Timestamp, today: dict[str, pd.DataFrame], upper_air: dict[str, np.ndarray], sites: pd.DataFrame, ground: np.ndarray, version2: np.ndarray) -> dict:
    """Version 3's chances for one day. `stay_*` is what the place and the season add to the second step, so that anyone can work out a window from the file."""
    run = pd.DatetimeIndex([day - pd.Timedelta(days=1)])
    air = {s: snowfall3.air(v[None], run, sites, ground) for s, v in upper_air.items()}
    parts, out = {}, {"fell_version2": version2}
    for p, (source, above, _) in PARTS3.items():
        d = snowfall3.with_air(today[source], air[above])
        parts[p] = steps3[p].fell(d)
        out[f"stay_{p}"] = steps3[p].stay(d)
    return out | {f"fell_{n}": snowfall3.odds_mean([parts[p] for p in ps]) for n, ps in FELL3.items()} | {f"fellpart_{p}": v for p, v in parts.items()}


def second_step3(steps3: dict) -> dict:
    return {p: [float(v) for v in steps3[p].g[:4]] for p in PARTS3}


def to_json(q: pd.DataFrame, head: dict) -> dict:
    g = lambda r, k: {c[len(k) + 1:]: round(float(r[c]), 4) for c in q if c.startswith(k + "_")}  # noqa: E731
    return {**head, "sites": [{"id": r.site_id, "cover": g(r._asdict(), "cover"), "fell": g(r._asdict(), "fell"), "fell_parts": g(r._asdict(), "fellpart"),
                               "amount": g(r._asdict(), "amount"), "melt": g(r._asdict(), "melt"),
                               **({"stay": s} if (s := g(r._asdict(), "stay")) else {})} for r in q.itertuples()]}


GROUPS = (("cover", "cover"), ("fell", "fell"), ("part", "fell_parts"), ("amount", "amount"), ("melt", "melt"), ("stay", "stay"))


def from_json(files: list[Path]) -> pd.DataFrame:
    rows = []
    for f in files:
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        for s in d["sites"]:
            rows.append({"site_id": s["id"], "date": pd.Timestamp(d["for"]), **{f"{a}_{k}": v for a, b in GROUPS for k, v in s.get(b, {}).items()}})
    return pd.DataFrame(rows)


def snowfall_windows(w: pd.DataFrame, d: pd.DataFrame, second: dict[str, list[float]], second3: dict[str, list[float]] | None = None) -> pd.DataFrame:
    """The chance of each window from the published daily numbers. A window that touches a day without a published file is left out.
    With `second3` the names in FELL3 are version 3's, and version 2 stands in on the days whose file has no version 3."""
    d = d.sort_values(KEY, ignore_index=True)
    k, row, which = snowfall.days_of(w, d)
    if k.empty:
        return k
    odds = lambda s, g: snowfall2.lasting(pd.DataFrame({"melt": d[f"melt_{s}"], "amount": d[f"amount_{s}"]}), row, which) @ np.array(g)  # noqa: E731
    chance = lambda z: 1 / (1 + np.exp(-z))  # noqa: E731
    lasted = {p: chance(odds(PART_READS[p], g)) for p, g in second.items()}
    daily = {n: parts_mean({p: d[f"part_{p}"].to_numpy()[row] for p in ps}, ps) * parts_mean(lasted, ps) for n, ps in FELL.items()}
    if second3 is not None:
        daily["version2"] = daily["maloti"]
        daily |= {n: daily[old] for n, old in STANDS_IN.items()}
        if "part_noaa3" in d:
            held = d[[f"{a}_{p}" for a in ("part", "stay") for p in PARTS3]].notna().all(axis=1).to_numpy()[row]
            lasted = {p: chance(odds(PARTS3[p][0], g) + d[f"stay_{p}"].to_numpy()[row]) for p, g in second3.items()}
            for n, ps in FELL3.items():
                daily[n] = np.where(held, snowfall3.odds_mean([d[f"part_{p}"].to_numpy()[row] for p in ps]) * parts_mean(lasted, ps), daily[n])
    out = {n: snowfall.join(q, which, len(k)) for n, q in daily.items()}
    return k.assign(y=k.fell, date=k.closed, **out)


def looks_sentinel(s: pd.DataFrame) -> pd.DataFrame:
    s = s[s.valid_fraction >= CLEAR_SHARE]
    return pd.DataFrame({"site_id": s.site_id, "date": pd.to_datetime(s.date), "y": (s.snow_share >= SNOW_SHARE).astype(int)})


def versus(p: pd.DataFrame, rivals: list[str], draws: int, seed: int) -> dict:
    """Error removed by `maloti`, with the wider of two ranges: days drawn, and whole weeks drawn."""
    out = {}
    week = p.assign(date=p.date.dt.year * 100 + p.date.dt.day_of_year // 7)
    for r in rivals:
        a, b = (review.compare(x, "maloti", r, draws, seed) for x in (p, week))
        low, high = zip(a["skill_95pct"], b["skill_95pct"], strict=True)
        out[r] = {"removed": a["skill"], "range": [min(low), max(high)]}
    return out


def judge(p: pd.DataFrame, models: tuple, ecmwf: tuple, proto: Protocol, days_needed: int) -> dict:
    """Scores for one judge. `p` has y, date, winter and one column per model."""
    snowy = p[p.y == 1]
    r = {"mornings": len(p), "snowy": len(snowy), "snowy_days": int(snowy.date.nunique()), "seen": float(p.y.mean()) if len(p) else None,
         "error": {m: float(((p[m] - p.y) ** 2).mean()) for m in models} if len(p) else {}, "said": {m: float(p[m].mean()) for m in models} if len(p) else {}}
    r["enough"] = bool(r["snowy"] >= 100 and r["snowy_days"] >= days_needed)
    if r["snowy"] and p.date.nunique() > 1:
        u = proto["uncertainty"]
        r["over"] = versus(p, [m for m in models if m != "maloti"], u["bootstrap_draws"], u["seed"])
        r["level"] = float(p.maloti.sum() / r["snowy"])
        r["clear_over_ecmwf"] = bool(all(r["over"][e]["range"][0] > 0 for e in ecmwf))
    return r


def verdict(sentinel: dict, own: dict) -> str:
    if not sentinel["enough"]:
        return "cannot decide"
    return "win" if sentinel["clear_over_ecmwf"] and own.get("clear_over_ecmwf") and 0.8 <= sentinel["level"] <= 1.25 else "no win shown"
