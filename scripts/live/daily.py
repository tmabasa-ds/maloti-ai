"""One afternoon of the live run (docs/LIVE_2027_DESIGN.md): fetch what has arrived, make tomorrow's chances, write them to the store.

    python scripts/live/daily.py --store live --models models/live

The store is a checkout of the branch `live`: forecasts/DAY.npz (cropped runs), air/DAY.npz (the air above the mountains), viirs/DAY.csv, outlooks/DAY.json. Nothing in outlooks/ is ever written
twice. Before 17:00 UTC the script stops quietly if a file is still on its way. After that it uses what is there and says so. From 20:00 UTC it writes nothing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
import gefs_later  # noqa: E402
import viirs_raw  # noqa: E402

from maloti import live  # noqa: E402
from maloti.providers import ai_weather, gefs, upper  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "practice"
PATIENCE = pd.Timedelta(hours=17)  # after this the run uses what is there
LAST_PASS = "125"  # every early afternoon pass over the sites has begun by 12:50 UTC
GROUNDS = {"noaa": "gefs", "ecmwf": "gfs", "ecmwf_ens": "gefs"}  # the ground each forecast was found to follow, data/practice/ai_weather1_grounds.json


class NotYet(Exception):
    pass


def _noaa(job):
    run, member, late = job
    if not late:
        return gefs._member_job((run, member, "dewpoint"))
    try:
        return gefs_later.member((run, member))
    except Exception as e:  # a 06 UTC file that cannot be read counts as missing: the 00 UTC runs stand
        print(f"::warning::NOAA 06 UTC {member}: {type(e).__name__}: {e}", flush=True)
        return None


def _ecmwf(job):
    """None when the run is not there yet, or when the 06 UTC run cannot be read."""
    source, run, hour = job
    try:
        return ai_weather._ecmwf_job((source, run, hour, ai_weather.STEPS if hour == 0 else gefs_later.STEPS))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if not hour:
            raise RuntimeError(f"HTTP {e.code} for {e.url}") from None
        print(f"::warning::{source} 06 UTC: HTTP {e.code} for {e.url}", flush=True)
        return None
    except Exception as e:
        if not hour:
            raise
        print(f"::warning::{source} 06 UTC: {type(e).__name__}: {e}", flush=True)
        return None


def fetch_runs(day: pd.Timestamp, need_late: bool) -> dict:
    """The forecasts issued on `day`: 00 UTC, with 06 UTC laid over it when all three sources have it."""
    jobs = [(day, m, late) for late in (False, True) for m in gefs.MEMBERS]
    with ProcessPoolExecutor(8) as ex:
        n, e = ex.map(_noaa, jobs), ex.map(_ecmwf, [(s, day, h) for h in (0, 6) for s in ("ifs", "ens")])
        n, (ifs, ens, ifs6, ens6) = list(n), e
    early, late = n[:5], n[5:]
    if any(x is None for x in (*early, ifs, ens)):
        raise NotYet(f"a 00 UTC run of {day:%Y-%m-%d} is missing")
    got_late = not any(x is None for x in (*late, ifs6, ens6))
    if need_late and not got_late:
        raise NotYet("a 06 UTC run is still on its way: " + ", ".join(s for s, x in (("NOAA", None if any(m is None for m in late) else 1), ("ECMWF", ifs6), ("ECMWF ensemble", ens6)) if x is None))
    out = {f"noaa_{k}": (early[0][k][None] if k == "wind" else np.stack([m[k] for m in early])).copy() for k in gefs.SHAPES}
    f = {"ecmwf": {k: ifs[k][None].copy() for k in ("precip", "temp")}, "ecmwf_ens": {k: ens[k].copy() for k in ("precip", "temp")}}
    if got_late:
        for k in gefs.SHAPES:
            new = late[0][k][None] if k == "wind" else np.stack([m[k] for m in late])
            out[f"noaa_{k}"][:, 1 if k == "swe" else gefs_later.KEEP[k]] = new
        for s, x in (("ecmwf", {k: ifs6[k][None] for k in ("precip", "temp")}), ("ecmwf_ens", ens6)):
            for k in ("precip", "temp"):
                f[s][k][:, 1:] = x[k]
    out |= {f"{s}_{k}": v.astype("float32") for s, d in f.items() for k, v in d.items()}
    return {**out, "meta": json.dumps({"day": f"{day:%Y-%m-%d}", "hour": 6 if got_late else 0})}


def _air(job):
    source, day, hour = job
    return {"noaa": upper.noaa, "ecmwf": upper.ecmwf}[source](day, hour, gefs.STEPS if hour == 0 else gefs_later.STEPS)


def fetch_air(day: pd.Timestamp, hour: int) -> dict:
    """The air at 850, 700 and 500 hPa from the same runs as the forecasts: 00 UTC, with 06 UTC laid over it if `hour` is 6."""
    jobs = [(s, day, h) for h in ((0, 6) if hour == 6 else (0,)) for s in ("noaa", "ecmwf")]
    with ProcessPoolExecutor(4) as ex:
        got = dict(zip(jobs, ex.map(_air, jobs), strict=True))
    out = {s: got[s, day, 0] for s in ("noaa", "ecmwf")}
    for s in out if hour == 6 else ():
        out[s][:, :, 1:] = got[s, day, 6]
    return {**{s: upper.pack(v[None])[0] for s, v in out.items()}, "meta": json.dumps({"day": f"{day:%Y-%m-%d}", "hour": hour})}


def get_air(store: Path, day: pd.Timestamp, patient: bool) -> tuple[dict | None, dict]:
    """(source: air, what the day's file says about it). A fault here never costs the day: after `PATIENCE` version 2 stands in, and the file says so."""
    f = store / "air" / f"{day:%Y-%m-%d}.npz"
    try:
        if not f.exists():
            f.parent.mkdir(exist_ok=True)
            with np.load(store / "forecasts" / f.name) as z:
                hour = json.loads(str(z["meta"]))["hour"]
            got = fetch_air(day, hour)
            save(f, lambda p: np.savez_compressed(p, **got))
            print("upper air of", day.date(), flush=True)
        with np.load(f) as z:
            return {s: upper.unpack(z[s][None])[0] for s in ("noaa", "ecmwf")}, {f"air/{f.name}": live.sha256(f)}
    except Exception as e:
        why = f"no upper air ({type(e).__name__}: {e})"
        if patient:
            raise NotYet(why) from None
        print(f"::warning::{why}. Version 2 of the snowfall model stands in.", flush=True)
        return None, {}


def fetch_images(day: pd.Timestamp, need_all: bool) -> tuple[pd.DataFrame, dict, list]:
    """(site passes, satellite: complete or not, satellites that could not be read). A satellite that cannot be read is waited for while
    `need_all`; after that the run goes on without it."""
    arrived, got, broken = {}, [], []

    def fault(s, e):
        why = f"images of {s} on {day:%Y-%m-%d} cannot be read ({type(e).__name__}: {e})"
        if need_all:
            raise NotYet(why) from None
        print(f"::warning::{why}", flush=True)
        arrived[s] = False
        broken.append(s)

    for s in live.SATS:
        try:
            last = [max(viirs_raw.listing(s, p, day), default="")[10:13] for p in (viirs_raw.GEO, *viirs_raw.BANDS.values())]
            arrived[s] = min(last) >= LAST_PASS
        except Exception as e:
            fault(s, e)
    if need_all and not all(arrived.values()):
        raise NotYet("images still on their way: " + ", ".join(s for s, ok in arrived.items() if not ok))
    for s in live.SATS:
        if s not in broken:
            try:
                got.append(viirs_raw.read_days(s, pd.DatetimeIndex([day])))
            except Exception as e:
                fault(s, e)
    got = [g for g in got if len(g)]
    return (pd.concat(got, ignore_index=True) if got else pd.DataFrame()), arrived, broken


def save(f: Path, write) -> None:
    """A file is whole or not there at all."""
    part = f.with_name(f"part-{f.name}")
    try:
        write(part)
        part.replace(f)
    finally:
        part.unlink(missing_ok=True)


def join_runs(store: Path, runs: pd.DatetimeIndex, noaa_out: Path) -> tuple[dict, dict]:
    held, hours = [], {}
    for r in runs:
        with np.load(store / "forecasts" / f"{r:%Y-%m-%d}.npz") as z:
            held.append({k: z[k] for k in z.files})
        hours[f"{r:%Y-%m-%d}"] = json.loads(str(held[-1]["meta"]))["hour"]
    meta = {"source": "operational", "hum_kind": "dewpoint", "runs": [f"{r:%Y-%m-%d}" for r in runs], "incomplete_runs": []}
    np.savez(noaa_out, meta=json.dumps(meta), **{k: np.stack([h[f"noaa_{k}"] for h in held]) for k in gefs.SHAPES})
    whole = lambda s, k: np.stack([h[f"{s}_{k}"] for h in held]).astype(float)  # noqa: E731
    return {s: {"runs": runs, "precip": np.clip(whole(s, "precip"), 0, None), "temp": whole(s, "temp")} for s in ("ecmwf", "ecmwf_ens")}, hours


def make(a, now: pd.Timestamp) -> str:
    today = now.normalize()
    target = live.check_day(today + pd.Timedelta(days=1))
    out = a.store / "outlooks" / f"{target:%Y-%m-%d}.json"
    if out.exists():
        return "done already"
    deadline = target + live.DEADLINE
    if now >= deadline:
        return "too late"
    patient = now < today + PATIENCE
    taught, known = live.load(a.models)
    steps3, known3 = live.load(a.models / "snowfall3")
    for d in ("forecasts", "viirs", "outlooks"):
        (a.store / d).mkdir(parents=True, exist_ok=True)
    runs = pd.date_range(live.first_run(target), today)
    gaps = []
    for r in runs:
        f = a.store / "forecasts" / f"{r:%Y-%m-%d}.npz"
        if f.exists():
            continue
        try:
            got = fetch_runs(r, need_late=patient)
        except Exception as e:
            if patient or r == today:
                raise
            # an old run that can no longer be read must not stop every later day. Its day is left out, as the training left such days out
            print(f"::warning::the forecasts of {r:%Y-%m-%d} cannot be read ({type(e).__name__}: {e}). The history goes on without them.", flush=True)
            gaps.append(f"{r:%Y-%m-%d}")
            continue
        save(f, lambda p, got=got: np.savez_compressed(p, **got))
        print("forecasts of", r.date(), flush=True)
    runs = runs[~runs.isin(pd.to_datetime(gaps))]
    upper_air, air_input = get_air(a.store, today, patient)
    status_file = a.store / "viirs" / "arrived.json"
    status = json.loads(status_file.read_text()) if status_file.exists() else {}
    for d in runs:
        key = f"{d:%Y-%m-%d}"
        if not all(status.get(key, {"": False}).values()) and (key not in status or d >= today - pd.Timedelta(days=3)):
            t, status[key], broken = fetch_images(d, need_all=patient and d == today)
            held = a.store / "viirs" / f"{key}.csv"
            if broken and held.exists() and held.stat().st_size > 5:  # keep what was read before
                old = pd.read_csv(held)
                t = pd.concat([t, old[old.sat.isin(broken)]], ignore_index=True)
            save(held, lambda p, t=t: t.to_csv(p, index=False))
            save(status_file, lambda p: p.write_text(json.dumps(dict(sorted(status.items())), indent=0) + "\n"))
            print("images of", key, len(t), "site passes", flush=True)
    files = [f for r in runs if (f := a.store / "viirs" / f"{r:%Y-%m-%d}.csv").stat().st_size > 5]
    passes = pd.concat([pd.read_csv(f) for f in files], ignore_index=True) if files else pd.DataFrame()
    sites = pd.read_csv(DATA / "sites.csv")
    with tempfile.TemporaryDirectory() as tmp:
        ecmwf, hours = join_runs(a.store, runs, Path(tmp) / "gefs.npz")
        grounds = {s: pd.read_csv(DATA / f"{g}_orography.csv", index_col=0).to_numpy() for s, g in GROUNDS.items()}
        q = live.chances(taught, target, Path(tmp) / "gefs.npz", ecmwf, passes, sites, grounds, steps3, upper_air)
    todays = passes[passes.date == f"{today:%Y-%m-%d}"] if len(passes) else passes
    passed = lambda s: sorted({f"{int(v):04d}" for v in todays[todays.sat == s].pass_utc}) if len(todays) else []  # noqa: E731
    key = f"{today:%Y-%m-%d}"
    head = {"schema": "maloti.live/1", "for": f"{target:%Y-%m-%d}", "kind": live.kind(target), "made_at": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M:%SZ}", "deadline": f"{deadline:%Y-%m-%dT%H:%M:%SZ}",
            "forecast_runs": f"{key} {hours[key]:02d} UTC", "images": {s: {"arrived": status[key][s], "passes": passed(s)} for s in live.SATS},
            "newest_image": str(passes.date.max()) if len(passes) else None, "model": known["sha256"],
            "snowfall": {"version": 3, "model": known3["sha256"]} if upper_air else {"version": 2, "model": known["sha256"]}, "code": os.environ.get("GITHUB_SHA", "local"),
            "inputs": {f"forecasts/{key}.npz": live.sha256(a.store / "forecasts" / f"{key}.npz"), f"viirs/{key}.csv": live.sha256(a.store / "viirs" / f"{key}.csv"),
                       **air_input},
            **({"history_gaps": gaps} if gaps else {}),
            "note": "Research. Chances of snow at study sites, not a warning and not travel or safety advice."}
    if pd.Timestamp.now("UTC").tz_localize(None) >= deadline and not a.now:
        return "too late"
    save(out, lambda p: p.write_text(json.dumps(live.to_json(q, head), separators=(",", ":")) + "\n", encoding="utf-8"))
    best = q.loc[q.cover_maloti.idxmax()]
    print(f"{target:%d %B %Y}: snow on the ground, highest {best.cover_maloti:.1%} at {best.site_id}; ECMWF there {best.cover_ecmwf:.1%}; fresh snow, highest {q.fell_maloti.max():.1%}")
    return "made"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--now", help="pretend it is this time (UTC), for checks only; never used in the published run")
    a = ap.parse_args(argv)
    now = pd.Timestamp(a.now) if a.now else pd.Timestamp.now("UTC").tz_localize(None)
    try:
        state = make(a, now)
    except NotYet as e:
        state = f"waiting: {e}"
        if now >= now.normalize() + PATIENCE:
            raise SystemExit(state) from None
    print(state)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"state={state.split(':')[0]}\nday={now.normalize() + pd.Timedelta(days=1):%Y-%m-%d}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
