"""The version with ECMWF beside the map, winter 2027 (docs/SNOW_MAP_BESIDE_2027_DESIGN.md). Nothing here reaches the site or the live run.

    python scripts/map/beside.py make --live live --map map --store beside --models models/live
    python scripts/map/beside.py score --store beside --box s2_2027.npz --before fresh_judged{lead}.pkl --out data/map/beside.json

`make` only reads `live` and `map`, checkouts of those branches, and writes to `beside`: chances/DAY-LEAD.npz (every version's chance at every
place) and ecmwf/DAY.npz (ECMWF's run of that day, hours 6 to 78). `score` is run once, after 10 October 2027; `--box` is what sentinel2_box.py
makes of the winter, and `--before` the judged mornings of 2025 and 2026 that fresh.py `score` left.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "live"), str(Path(__file__).resolve().parents[1] / "data")]
import days as longer  # noqa: E402  (scripts/map/days.py)
import fresh  # noqa: E402

from maloti import blind, ecmwf_rival, everywhere, fine, live, round8  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402
from maloti.providers import ai_weather, gefs  # noqa: E402

KEY, STEPS = ["site_id", "date"], (*gefs.STEPS, *gefs.FAR_STEPS)
VERSIONS = ["now", "new", "satellite", "noaa", "ecmwf_terrain"]
FIRST, LAST, READ_FROM = pd.Timestamp("2027-05-01"), pd.Timestamp("2027-09-30"), pd.Timestamp("2027-10-11")
GIVE_UP_HOUR = 20  # UTC: from then on the day is made without ECMWF's run if it is still missing


def ecmwf_runs(store: Path, runs: pd.DatetimeIndex) -> dict:
    """ECMWF's main forecast from every run, kept in ecmwf/DAY.npz. A run that cannot be had is nan, and asked for again the next day."""
    (store / "ecmwf").mkdir(parents=True, exist_ok=True)
    held = []
    for r in runs:
        file = store / "ecmwf" / f"{r:%Y-%m-%d}.npz"
        if not file.exists():
            try:
                got = ai_weather._ecmwf_job(("ifs", r, 0, STEPS))
                if got is None or not all(np.isfinite(got[k]).all() for k in ("precip", "temp")):
                    raise ValueError("the run is not whole")
                np.savez_compressed(file, **{k: got[k].astype("float32") for k in ("precip", "temp")})
            except Exception as e:  # noqa: BLE001
                print(f"::warning::ECMWF {r.date()}: {type(e).__name__}: {e}", flush=True)
                held.append(None)
                continue
        with np.load(file) as z:
            held.append({k: z[k].astype(float) for k in ("precip", "temp")})
    shape = {"precip": (len(STEPS), len(gefs.LATS), len(gefs.LONS)), "temp": (len(STEPS), len(gefs.LATS), len(gefs.LONS))}
    f = {k: np.stack([np.full(shape[k], np.nan) if h is None else h[k] for h in held])[:, None] for k in shape}
    return {"runs": runs, "precip": np.clip(f["precip"], 0, None), "temp": f["temp"]}


def versions(t: live.Taught, models: dict, places: pd.DataFrame, sites: pd.DataFrame, read: pd.DataFrame, noaa: Path, far: Path, grounds: dict, forecast: dict,
             lead: int, chunk: int = 450) -> pd.DataFrame:
    """Every version's chance at every place, for the morning `lead` days after the newest run. `new` is `now` where ECMWF's run is missing."""
    day, out = forecast["runs"][-1] + pd.Timedelta(days=lead), []
    chance = lambda ms, x: np.mean([m.predict_proba(x)[:, 1] for m in ms], axis=0)  # noqa: E731
    for k in range(0, len(places), chunk):
        some = places.iloc[k:k + chunk]
        at = everywhere.inputs(t, some, sites, read, noaa, grounds, lead, far, True)
        at = at[at.date == day].merge(some[["site_id"]], on="site_id", how="right", validate="1:1")
        q = at[KEY].assign(**{n: chance(t.cover[c][1], at[t.cover[c][0]]) for n, c in (("now", "maloti"), ("satellite", "satellite"), ("noaa", "noaa"))})
        q["new"], q["ecmwf_terrain"] = q.now, np.nan
        e = ecmwf_rival.features(forecast, fresh.orography("gfs"), some, lead)
        e = e[e.date == day][[*KEY, *ecmwf_rival.PLAIN]].rename(columns=dict(zip(ecmwf_rival.PLAIN, fresh.PLAIN, strict=True)))
        if len(e):
            x = at.merge(e, on=KEY, how="left", validate="1:1")
            for name, model in (("new", "ecmwf"), ("ecmwf_terrain", "ecmwf_terrain")):
                columns, m = models[model]
                q[name] = chance([m], x[columns])
        out.append(q)
    return pd.concat(out, ignore_index=True)


def make(a) -> str:
    from daily import join_runs  # scripts/live/daily.py; here, because the score needs neither eccodes nor pillow
    from tomorrow import later_hours

    now = pd.Timestamp.now("UTC").tz_localize(None)
    eve = pd.Timestamp(a.run) if a.run else now.normalize()
    todo = [n for n in longer.LEADS if 5 <= (eve + pd.Timedelta(days=n)).month <= 9 and not (a.store / "chances" / f"{eve + pd.Timedelta(days=n):%Y-%m-%d}-{n}.npz").exists()]
    if not todo:
        return "done already, or out of season"
    if not (a.live / "forecasts" / f"{eve:%Y-%m-%d}.npz").exists() or not (a.map / "readings" / f"{eve:%Y-%m-%d}.csv.gz").exists():
        return "waiting for the live run and the map"
    runs = pd.date_range(live.first_run(eve + pd.Timedelta(days=1)), eve)
    forecast = ecmwf_runs(a.store, runs)
    there = bool(np.isfinite(forecast["precip"][-1]).all())
    if not there and now < eve + pd.Timedelta(hours=GIVE_UP_HOUR):
        return "waiting for ECMWF"
    taught, about = live.load(a.models)
    sites, places = longer.everyone()
    r = pd.concat([pd.read_csv(a.map / "readings" / f"{d:%Y-%m-%d}.csv.gz") for d in runs], ignore_index=True).assign(date=lambda t: pd.to_datetime(t.date))
    grounds = {"noaa": fresh.orography("gefs")}
    (a.store / "chances").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        near, far = Path(tmp) / "near.npz", Path(tmp) / "far.npz"
        join_runs(a.live, runs, near)
        later_hours(a.map, runs, far)
        for lead in todo:
            day = eve + pd.Timedelta(days=lead)
            (cover, one), (models, two) = fine.load(longer.MODEL, f"circles_{lead}"), fine.load(longer.MODEL, f"fresh_{lead}")
            t = live.Taught(taught.reader, taught.reader_inputs, cover, {}, longer.plan(longer.t_proto(), lead))
            read = round8.by_day(r, [*sites.site_id, *places.site_id], pd.date_range(runs[0] + pd.Timedelta(days=1), day))
            q = versions(t, models, places, sites, read, near, far, grounds, forecast, lead)
            meta = {"schema": "maloti.beside/1", "for": f"{day:%Y-%m-%d}", "lead": lead, "ecmwf": there, "made_at": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M:%SZ}",
                    "models": {"live": about["sha256"], "circles": one["sha256"], "fresh": two["sha256"]}}
            np.savez_compressed(a.store / "chances" / f"{day:%Y-%m-%d}-{lead}.npz", meta=json.dumps(meta), site_id=q.site_id.to_numpy("U"), **{n: q[n].to_numpy("float32") for n in VERSIONS})
            print(day.date(), lead, "ecmwf" if there else "no ecmwf", q[VERSIONS].mean().round(4).to_dict(), flush=True)
    return "made"


def kept(store: Path, lead: int, added) -> tuple[pd.DataFrame, dict]:
    """The chances of the winter that were on the branch in time. `added` gives the time (UTC) at which a file came onto the branch."""
    parts, about = [], {"missing": 0, "late": 0, "without_ecmwf": 0, "models": []}
    for day in pd.date_range(FIRST, LAST):
        file = store / "chances" / f"{day:%Y-%m-%d}-{lead}.npz"
        if not file.exists():
            about["missing"] += 1
        elif added(file) >= day - pd.Timedelta(days=1):
            about["late"] += 1
        else:
            with np.load(file) as z:
                meta = json.loads(str(z["meta"]))
                parts.append(pd.DataFrame({"site_id": z["site_id"], "date": day, **{n: z[n] for n in VERSIONS}}))
            about["without_ecmwf"] += not meta["ecmwf"]
            if meta["models"] not in about["models"]:
                about["models"].append(meta["models"])
    return pd.concat(parts, ignore_index=True), about


def on_branch(file: Path) -> pd.Timestamp:
    """The newest change to the file, so a file that was replaced counts from then."""
    s = subprocess.run(["git", "log", "-1", "--format=%cI", "--", str(file.resolve())], cwd=file.parent, capture_output=True, text=True, check=True).stdout.strip()
    return pd.Timestamp(s).tz_convert("UTC").tz_localize(None) if s else pd.Timestamp.max


def decide(p: pd.DataFrame, before: pd.DataFrame, u: dict) -> dict:
    """The rules, on the judged mornings `p` of 2027 and `before` of 2025 and 2026: site_id, date, y and every version, the new one as blind.MODEL."""
    m, rivals = blind.MODEL, ["now", "noaa"]
    f, both = p[p.satellite < 0.5], pd.concat([before, p], ignore_index=True)
    every, bare, pooled = blind.judge(p, rivals, u), blind.judge(f, rivals, u), blind.judge(both[both.satellite < 0.5], rivals, u)
    week = f.date.dt.year * 100 + f.date.dt.dayofyear // 7
    gain = ((f.now - f.y) ** 2 - (f[m] - f.y) ** 2).groupby(week).sum()
    enough = bool(bare["snowy"] >= 1000 and week[f.y == 1].nunique() >= 5)
    over = bare["over"]["now"]
    rules = {"fresh_less_error": over["removed"] > 0, "three_winters_range_above_zero": pooled["over"]["now"]["removed_95pct"][0] > 0,
             "fresh_finds_and_right": bare["calls"][m]["caught"] >= bare["calls"]["now"]["caught"] and bare["calls"][m]["right"] >= 0.7,
             "all_less_error_and_level": every["over"]["now"]["removed"] > 0 and 0.8 <= every["said"][m] / every["seen"] <= 1.25,
             "without_best_week": gain.sum() - gain.max() >= 0}
    rules = {k: bool(v) for k, v in rules.items()}
    return {"all": every, "fresh": bare, "fresh_three_winters": pooled, "enough_snow": enough, "rules": rules, "claim": enough and bool(over["removed_95pct"][0] > 0),
            "change_the_map": enough and all(rules.values())}


def score(a) -> str:
    if pd.Timestamp.now("UTC").tz_localize(None) < READ_FROM:
        raise SystemExit(f"The score is read once, from {READ_FROM.date()}")
    if a.out.exists():
        raise SystemExit("The score has been read already")
    places = longer.everyone()[1]
    truth, u = fresh.seen_at(places, a.box), load_protocol(longer.ROOT / "protocol" / "protocol.json")["uncertainty"]
    rec = {"schema": "maloti.beside-score/1", "leads": {}}
    for lead in longer.LEADS:
        q, about = kept(a.store, lead, on_branch)
        p = q.merge(truth, on=KEY, validate="1:1").rename(columns={"new": blind.MODEL}).assign(winter=lambda f: f.date.dt.year)
        p = p.merge(places[["site_id", "elevation_m", "site_km"]], on="site_id")
        p = p[(p.site_km >= fresh.NEW_KM) & (p.elevation_m >= fresh.LOWEST_M)]
        rec["leads"][str(lead)] = {"days": about, **decide(p, pd.read_pickle(str(a.before).format(lead=lead)), u)}
        print(lead, json.dumps({k: rec["leads"][str(lead)][k] for k in ("days", "enough_snow", "rules", "claim", "change_the_map")}), flush=True)
    a.out.write_text(json.dumps(rec, indent=1) + "\n")
    return "scored"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["make", "score"])
    for n in ("live", "map", "store", "models", "box", "out"):
        ap.add_argument(f"--{n}", type=Path)
    ap.add_argument("--before", help="the judged mornings of 2025 and 2026, with {lead} in the name")
    ap.add_argument("--run", help="the day of the newest run, today unless given")
    a = ap.parse_args(argv)
    print({"make": make, "score": score}[a.step](a))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
