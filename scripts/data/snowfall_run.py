"""Snowfall 1, as docs/SNOWFALL_1_DESIGN.md says. The choice is made and committed before the exam is opened.

    python scripts/data/snowfall_run.py choose   --gefs-dir /path/to/gefs --work /tmp/snowfall
    python scripts/data/snowfall_run.py exam     --gefs-dir /path/to/gefs --work /tmp/snowfall
    python scripts/data/snowfall_run.py stations --gefs-dir /path/to/gefs --work /tmp/snowfall

`choose` reads no winter after 2020 and writes data/practice/snowfall1_choice.json. `exam` needs that file and writes snowfall1.json.
`stations` runs after the exam and decides nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import practice, round3, round7, snowfall
from maloti.evaluation import evaluate, km_between
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import Data, read_all  # noqa: E402

CHOICE, RESULT = DATA / "snowfall1_choice.json", DATA / "snowfall1.json"
_shared: dict = {}


def _share(*shared):
    _shared["all"] = shared


def _job(job):
    """Daily chances at some rows, trained on some windows."""
    d, records, proto = _shared["all"]
    name, columns, hows, record, winters, near, at = job
    w = records[record]
    return name, at, snowfall.chances(d, w[w.winter.isin(winters) & ~w.site_id.isin(near)], columns, hows, proto, at)


def run(d: pd.DataFrame, records: dict, proto, jobs: list) -> pd.DataFrame:
    p = pd.DataFrame(np.nan, index=d.index, columns=list(dict.fromkeys(j[0] for j in jobs)))
    with ProcessPoolExecutor(4, initializer=_share, initargs=(d, records, proto)) as ex:
        for name, at, got in ex.map(_job, jobs):
            p.iloc[at, p.columns.get_loc(name)] = got
    return p


def held_out(d, records, proto, models: dict) -> pd.DataFrame:
    """Each winter to 2019 held out in turn. For a winter that taught the snow reader, the record comes from a reader that never saw it."""
    past = [w for w in sorted(d.winter.unique()) if w < round7.LAST_TAUGHT]
    return run(d, records, proto, [(n, c, h, w if w in records else None, [x for x in past if x != w], (), np.flatnonzero(d.winter == w)) for n, (c, h) in models.items() for w in past])


def own_windows(records: dict) -> pd.DataFrame:
    base = records[None]
    return pd.concat([g if w not in records else records[w][records[w].winter == w] for w, g in base.groupby("winter")], ignore_index=True)


def parts(chosen: str) -> dict:
    """The chosen model and every rival: name -> (inputs, kinds of model averaged)."""
    return {chosen: (snowfall.CANDIDATES[chosen], snowfall.kind(chosen, chosen)), **{n: (c, ("linear",)) for n, c in snowfall.RIVALS.items()},
            "no_terrain": (snowfall.no_terrain(chosen), snowfall.kind("no_terrain", chosen))}


def choose(a, proto) -> None:
    data = Data(a.gefs_dir, proto, round7.LAST_TAUGHT)
    d = snowfall.daily(data.weather, data.sites)
    records = {w: snowfall.windows(snowfall.looks_read(data.readers.read(w)), snowfall.MAX_DAYS) for w in (None, 2017, 2018, 2019)}
    single = {"linear": (snowfall.AT_SITE, ("linear",)), "trees": (snowfall.AT_SITE, ("trees",)), "_linear_days": (snowfall.CANDIDATES["blend_days"], ("linear",)), "_trees_days": (snowfall.CANDIDATES["blend_days"], ("trees",))}
    p = held_out(d, records, proto, single)
    p["blend"], p["blend_days"] = (p.linear + p.trees) / 2, (p._linear_days + p._trees_days) / 2
    s = snowfall.score_windows(own_windows(records), d, p[list(snowfall.CANDIDATES)])
    error = {n: float(((s[n] - s.y) ** 2).mean()) for n in snowfall.CANDIDATES}
    best = min(error, key=error.get)
    rec = {"schema": "maloti.snowfall1-choice/1", "winters": [int(s.winter.min()), int(s.winter.max())], "windows": len(s), "snowfalls": int(s.y.sum()), "error": error, "chosen": best}
    CHOICE.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


def judged(s: pd.DataFrame, chosen: str, rivals: list[str], u: dict) -> dict:
    models = [chosen, *rivals]
    return {"windows": len(s), "snowfalls": int(s.y.sum()), "snowfall_dates": int(s[s.y == 1].closed.nunique()), "expected": {m: float(s[m].sum()) for m in models},
            "scores": {m: evaluate(s.y, s[m]) for m in models}, "gain": [snowfall.gain(s, chosen, r, u["bootstrap_draws"], u["seed"]) for r in rivals],
            "reliability": {m: practice.reliability(s, m) for m in models}}


def exam(a, proto) -> None:
    chosen, u = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"], proto["uncertainty"]
    data = Data(a.gefs_dir, proto, max(round7.EXAM))
    d, read = snowfall.daily(data.weather, data.sites), data.readers.read(None)
    looks = snowfall.looks_read(read)
    record = snowfall.windows(looks, snowfall.MAX_DAYS)
    past, at = sorted(w for w in d.winter.unique() if w < round7.LAST_TAUGHT), np.flatnonzero(d.winter.isin(round7.EXAM))
    models = parts(chosen)
    p = run(d, {None: record}, proto, [(n, c, h, None, past, (), at) for n, (c, h) in models.items()])
    km, region = pd.DataFrame(round3.distances(data.sites), index=data.sites.site_id, columns=data.sites.site_id), practice.regions(data.sites)
    groups = [region.index[region == r] for r in sorted(region.unique())]
    far = run(d, {None: record}, proto, [(n, *models[n], None, past, tuple(km.index[km[g].min(axis=1) <= 15]), np.flatnonzero(d.winter.isin(round7.EXAM) & d.site_id.isin(g))) for n in (chosen, "noaa") for g in groups])
    d[snowfall.KEY + ["winter"]].join(p).join(far.add_prefix("far_")).iloc[at].to_pickle(a.work / "exam.pkl")

    rivals = [m for m in models if m != chosen]
    recent = lambda w: w[w.winter.isin(round7.EXAM)]  # noqa: E731
    own = snowfall.score_windows(recent(record), d, p)
    seen = snowfall.looks_sentinel(read_all(("sentinel2",)))
    sentinel = snowfall.score_windows(recent(snowfall.windows(seen, snowfall.SENTINEL_MAX_DAYS)), d, p)
    away = snowfall.score_windows(recent(record), d, far)
    rec = {"schema": "maloti.snowfall1/1", "chosen": chosen, "trained_on": [int(min(past)), int(max(past))], "exam": list(round7.EXAM),
           "own_record": judged(own, chosen, rivals, u), "sentinel2": judged(sentinel, chosen, rivals, u), "unseen_places": judged(away, chosen, ["noaa"], u)}
    clear = {(k, g["against"]): g["clear"] for k in ("own_record", "sentinel2", "unseen_places") for g in rec[k]["gain"]}
    level = rec["own_record"]["expected"][chosen] / rec["own_record"]["snowfalls"]
    rec["conditions"] = {"beats_noaa": clear["own_record", "noaa"], "beats_season": clear["own_record", "season"], "beats_noaa_on_sentinel2": clear["sentinel2", "noaa"],
                         "beats_noaa_at_unseen_places": clear["unseen_places", "noaa"], "level_right": bool(0.8 <= level <= 1.25)}
    rec["level"], rec["succeeded"] = level, all(rec["conditions"].values())
    error = lambda s: {m: float(((s[m] - s.y) ** 2).mean()) for m in models}  # noqa: E731
    rec["by_winter"] = [{"winter": int(w), "windows": len(g), "snowfalls": int(g.y.sum()), "expected": float(g[chosen].sum()), "error": error(g)} for w, g in own.groupby("winter")]
    rec["by_length"] = [{"days": int(n), "windows": len(g), "snowfalls": int(g.y.sum()), "expected": float(g[chosen].sum()), "error": error(g)} for n, g in own.groupby("days")]
    partly = snowfall.score_windows(recent(snowfall.windows(looks, snowfall.MAX_DAYS, start=(0.05, 0.5))), d, p)
    small = snowfall.score_windows(recent(snowfall.windows(looks, snowfall.MAX_DAYS, rise=0.05)), d, p)
    rec["partly_covered_start"], rec["rise_5_points"] = ({k: v for k, v in judged(s, chosen, rivals, u).items() if k != "reliability"} for s in (partly, small))
    both = own.merge(seen.rename(columns={"date": "closed", "amount": "s2_amount", "snow": "s2_snow"}), on=["site_id", "closed"])
    rec["closing_look_against_sentinel2"] = {"windows": len(both), "fell_and_snow": int((both.fell.eq(1) & both.s2_snow).sum()), "fell_but_bare": int((both.fell.eq(1) & ~both.s2_snow).sum()),
                                             "none_but_snow": int((both.fell.eq(0) & both.s2_snow).sum()), "none_and_bare": int((both.fell.eq(0) & ~both.s2_snow).sum())}
    RESULT.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    for k in ("own_record", "sentinel2", "unseen_places", "partly_covered_start", "rise_5_points"):
        j = rec[k]
        print(f"\n{k}: {j['windows']} windows, {j['snowfalls']} snowfalls on {j['snowfall_dates']} dates, expected", {m: round(v, 1) for m, v in j["expected"].items()})
        for g in j["gain"]:
            print(f"  over {g['against']}: {g['skill']:+.3f} winters [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] weeks [{g['skill_95pct_weeks'][0]:+.3f}, {g['skill_95pct_weeks'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
    print("\n", rec["conditions"], "level", round(level, 3), "SUCCEEDED" if rec["succeeded"] else "DID NOT SUCCEED")


def stations(a, proto) -> None:
    chosen = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"]
    data = Data(a.gefs_dir, proto, round7.LAST_TAUGHT)
    d = snowfall.daily(data.weather, data.sites)
    records = {w: snowfall.windows(snowfall.looks_read(data.readers.read(w)), snowfall.MAX_DAYS) for w in (None, 2017, 2018, 2019)}
    models = parts(chosen)
    p = held_out(d, records, proto, models)
    s = snowfall.score_windows(own_windows(records), d, p)
    every = pd.concat([d[["site_id", "date"]].join(p), pd.read_pickle(a.work / "exam.pkl")[["site_id", "date", *models]]], ignore_index=True)
    snow = pd.read_csv(DATA / "station_snow.csv", parse_dates=["date"])
    out = []
    for name, g in snow.groupby("station"):
        at = g.iloc[0]
        km = np.array([km_between(at.latitude, at.longitude, x, y) for x, y in zip(data.sites.latitude, data.sites.longitude, strict=True)])
        near = data.sites.site_id[(km <= 60) & (data.sites.elevation_m > at.elevation_m)]
        area = every[every.site_id.isin(near)].groupby("date")[list(models)].mean()
        rank = area.rank(pct=True)
        for day in g.date:
            covers = day + pd.Timedelta(days=1)  # the row for D holds the forecast from 00 UTC on D-1
            if covers in area.index:
                out.append({"station": name, "date": f"{day:%Y-%m-%d}", "sites": len(near), "chance": {m: float(area.loc[covers, m]) for m in models}, "rank": {m: float(rank.loc[covers, m]) for m in models}})
    rec = json.loads(RESULT.read_text(encoding="utf-8"))
    rec["stations"] = {"days": len(out), "dates": len({o["date"] for o in out}), "in_top_5pct": {m: int(sum(o["rank"][m] >= 0.95 for o in out)) for m in models}, "median_chance": {m: float(np.median([o["chance"][m] for o in out])) for m in models}, "list": out}
    rec["winters_2000_2019_held_out"] = judged(s, chosen, [m for m in models if m != chosen], proto["uncertainty"])
    RESULT.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    print({k: v for k, v in rec["stations"].items() if k != "list"})
    for o in out:
        print(o["station"], o["date"], o["sites"], {m: (round(o["chance"][m], 3), round(o["rank"][m], 3)) for m in (chosen, "noaa")})
    for g in rec["winters_2000_2019_held_out"]["gain"]:
        print(f"  2000-2019 over {g['against']}: {g['skill']:+.3f} {np.round(g['skill_95pct'], 3)} {g['winters_better']}/{g['winters']}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["choose", "exam", "stations"])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    {"choose": choose, "exam": exam, "stations": stations}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
