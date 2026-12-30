"""Score the published days (docs/LIVE_2027_DESIGN.md): fetch what Sentinel-2 has seen since, read our own record, and write scores.json and latest.json.

    python scripts/live/score.py --store live --models models/live [--no-fetch]

Rehearsal days and live days are kept apart. A day counts only if its file was logged before its deadline: attested.json, written by the workflow, says when.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
import sentinel2_check as s2  # noqa: E402

from maloti import live, round8, snowfall  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def sentinel(store: Path, days: pd.DatetimeIndex, fetch: bool) -> pd.DataFrame:
    """What Sentinel-2 saw on the published days. Only images not read before are read."""
    f = store / "judges" / "sentinel2.csv"
    known = pd.read_csv(f) if f.exists() else pd.DataFrame(columns=["site_id", "date", "scene", "valid_fraction", "snow_share"])
    if fetch and len(days):
        from pyproj import Transformer

        sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
        e, n = Transformer.from_crs(4326, 32735, always_xy=True).transform(sites.longitude, sites.latitude)
        tiles: dict[str, list] = {}
        for sid, x, y in zip(sites.site_id, e, n, strict=True):
            tiles.setdefault(s2.tile_of(x - s2.HALF_M, y + s2.HALF_M), []).append((sid, x, y))
        wanted, done = {f"{d:%Y%m%d}" for d in days}, set(known.scene)
        jobs = [(p, s) for t, s in tiles.items() for y, m in sorted({(d.year, d.month) for d in days}) for p in s2.listing(f"sentinel-s2-l2a-cogs/35/J/{t}/{y}/{m}/")]
        jobs = [(p, s) for p, s in jobs if (name := p.rstrip("/").split("/")[-1]).split("_")[2] in wanted and name not in done]
        with ProcessPoolExecutor(8) as ex:
            rows = [r for got in ex.map(s2.scene, jobs) for r in got]
        print(len(jobs), "new images,", len(rows), "site views", flush=True)
        if rows:
            new = pd.DataFrame(rows).round(4)
            known = (pd.concat([known, new], ignore_index=True) if len(known) else new).sort_values(["date", "site_id", "scene"])
            f.parent.mkdir(exist_ok=True)
            known.to_csv(f, index=False)
    return known.sort_values("valid_fraction").drop_duplicates(["site_id", "date"], keep="last")


def own_record(store: Path, taught: live.Taught, first: pd.Timestamp) -> pd.DataFrame:
    """The snow reader's own readings, day by day, from the stored measurements."""
    files = [f for f in sorted((store / "viirs").glob("2*.csv")) if f.stat().st_size > 5 and pd.Timestamp(f.stem) >= first]
    if not files:
        return pd.DataFrame(columns=[*live.KEY, "amount", "y"])
    t = pd.concat([pd.read_csv(f) for f in files], ignore_index=True).assign(date=lambda x: pd.to_datetime(x.date))
    return round8.by_day(round8.measure(taught.reader, t, taught.reader_inputs), sorted(t.site_id.unique()), pd.date_range(t.date.min(), t.date.max()))


def scores(d: pd.DataFrame, seen: pd.DataFrame, read: pd.DataFrame, taught: live.Taught, second3: dict) -> dict:
    cover = d.rename(columns={f"cover_{m}": m for m in live.COVER}).assign(winter=d.date.dt.year)
    looks = {"sentinel2": live.looks_sentinel(seen), "own_record": read[read.y.notna()][[*live.KEY, "y"]].astype({"y": int})}
    fresh = {"sentinel2": snowfall.windows(snowfall.looks_sentinel(seen), snowfall.SENTINEL_MAX_DAYS), "own_record": snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS)}
    out = {"days": int(d.date.nunique()), "cover": {k: live.judge(cover.merge(v, on=live.KEY, validate="1:1"), live.COVER, live.ECMWF_COVER, taught.proto, 10) for k, v in looks.items()}, "fell": {}}
    for k, w in fresh.items():
        p = live.snowfall_windows(w, d, taught.second_step(), second3) if len(w) else pd.DataFrame()
        out["fell"][k] = live.judge(p, live.ALL_FELL, live.ALL_ECMWF_FELL, taught.proto, 8) if len(p) else {"mornings": 0, "snowy": 0, "snowy_days": 0, "enough": False}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--no-fetch", action="store_true")
    a = ap.parse_args(argv)
    now = pd.Timestamp.now("UTC").tz_localize(None)
    taught, _ = live.load(a.models)
    second3 = live.second_step3(live.load(a.models / "snowfall3")[0])
    log = json.loads((a.store / "attested.json").read_text()) if (a.store / "attested.json").exists() else {}
    files = {pd.Timestamp(f.stem): f for f in sorted((a.store / "outlooks").glob("2*.json"))}
    in_time = {d: f for d, f in files.items() if (e := log.get(f"{d:%Y-%m-%d}")) and e["sha256"] == live.sha256(f) and pd.Timestamp(e["logged_at"]).tz_localize(None) <= d + live.DEADLINE}
    past = [d for d in in_time if d < now.normalize()]
    seen = sentinel(a.store, pd.DatetimeIndex(past), not a.no_fetch) if past else pd.DataFrame(columns=["site_id", "date", "valid_fraction", "snow_share"])
    rec = {"schema": "maloti.live-scores/1", "made_at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "finished": bool(now > live.LAST_SCORED + pd.Timedelta(days=5))}
    for name in ("rehearsal", "live"):
        mine = [d for d in past if live.kind(d) == name]
        rec[name] = scores(live.from_json([in_time[d] for d in mine]), seen, own_record(a.store, taught, min(mine) - pd.Timedelta(days=1)), taught, second3) if mine else {"days": 0}
        first = min(files, default=now) if name == "rehearsal" else live.FIRST_SCORED
        due = [d for d in pd.date_range(first.normalize(), now.normalize()) if live.kind(d) == name]
        rec[name]["missed"] = [f"{d:%Y-%m-%d}" for d in due if d not in in_time]
    if rec["finished"] and rec["live"]["days"]:
        rec["verdict"] = {k: live.verdict(rec["live"][k]["sentinel2"], rec["live"][k]["own_record"]) for k in ("cover", "fell")}
    (a.store / "scores.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for k in ("rehearsal", "live"):
        print(k, rec[k]["days"], "days, missed", rec[k]["missed"], json.dumps({q: rec[k][q]["sentinel2"] for q in ("cover", "fell") if q in rec[k]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
