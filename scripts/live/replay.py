"""Winters 2023 and 2024 again, one afternoon at a time, through the code of the live run and with the two satellites that still fly.

    python scripts/live/teach.py --gefs-dir G --ecmwf-dir E --out M --last 2022
    python scripts/live/replay.py --models M --gefs-dir LATER --ecmwf-dir E --lessons L --work W

The models learned nothing after 2022. The snow reader learned from every winter but the one replayed, with L as in docs/ROUND_9_DESIGN.md. LATER holds NOAA's
files with the 06 UTC run (gefs_later.py). ECMWF gets its 00 UTC run, because its 06 UTC run is not in our archive, so ECMWF is judged a little
harshly here and no claim rests on that. Each day is made from files cut off at the afternoon before. Writes data/practice/live_replay.json.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from daily import DATA, GROUNDS  # noqa: E402
from round7_run import read_all  # noqa: E402

from maloti import ai_weather as aw  # noqa: E402
from maloti import live, round3, round4, round8, snowfall  # noqa: E402
from maloti.providers import gefs  # noqa: E402

_held: dict = {}


def _load(a, w: int) -> None:
    t, _ = live.load(a.models)
    passes = read_all(("viirs_raw",))
    reader = round8.ViirsReader(passes, read_all(("sentinel2", "sentinel2_teaching")), t.proto, pd.read_pickle(a.lessons / f"outlook9.lessons_{w}.pkl"))
    t.reader = reader.models(w)
    with np.load(a.gefs_dir / f"gefs_{w}.npz") as z:
        noaa = json.loads(str(z["meta"])), {k: z[k] for k in gefs.SHAPES}
    _held.update(t=t, passes=passes[(passes.date.str[:4] == str(w)) & passes.sat.isin(live.SATS)], noaa=noaa,
                 ecmwf={s: aw.load(a.ecmwf_dir / f"{n}_{w}.npz") for s, n in (("ecmwf", "ifs"), ("ecmwf_ens", "ens"))},
                 sites=pd.read_csv(DATA / "sites.csv"), grounds={s: pd.read_csv(DATA / f"{g}_orography.csv", index_col=0).to_numpy() for s, g in GROUNDS.items()})


def _day(day: pd.Timestamp):
    h, eve = _held, day - pd.Timedelta(days=1)
    meta, data = h["noaa"]
    keep = pd.to_datetime(meta["runs"]) <= eve
    ecmwf = {}
    for s, f in h["ecmwf"].items():
        k = f["runs"] <= eve
        ecmwf[s] = {"runs": f["runs"][k], "precip": f["precip"][k], "temp": f["temp"][k]}
        if np.isnan(ecmwf[s]["precip"][-1]).any():
            return None
    if f"{eve:%Y-%m-%d}" in meta.get("incomplete_runs", []):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        np.savez(f"{tmp}/g.npz", meta=json.dumps({**meta, "runs": [r for r, k in zip(meta["runs"], keep, strict=True) if k]}), **{k: v[keep] for k, v in data.items()})
        return live.chances(h["t"], day, Path(tmp) / "g.npz", ecmwf, h["passes"][h["passes"].date <= f"{eve:%Y-%m-%d}"], h["sites"], h["grounds"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("models", "gefs-dir", "ecmwf-dir", "lessons", "work"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    a = ap.parse_args(argv)
    t, about = live.load(a.models)
    if about["winters_to"] != 2022:
        raise SystemExit("The replay needs models that learned nothing after 2022")
    parts = []
    for w in round8.SCORED:
        with ProcessPoolExecutor(4, initializer=_load, initargs=(a, w)) as ex:
            got = list(ex.map(_day, pd.date_range(f"{w}-05-01", f"{w}-09-30")))
        parts += [g for g in got if g is not None]
        print(w, sum(g is not None for g in got), "afternoons", flush=True)
    d = pd.concat(parts, ignore_index=True)
    d.to_pickle(a.work / "replay.pkl")
    s2 = read_all(("sentinel2",))
    p = d.rename(columns={f"cover_{m}": m for m in live.COVER}).assign(winter=d.date.dt.year, y=np.nan)
    rec = {"schema": "maloti.live-replay/1", "winters": list(round8.SCORED), "satellites": list(live.SATS), "cover": live.judge(round3.referee(p, s2), live.COVER, live.ECMWF_COVER, t.proto, 10)}
    pub = d.rename(columns={c: c.replace("fellpart_", "part_") for c in d})
    w = snowfall.windows(snowfall.looks_sentinel(s2), snowfall.SENTINEL_MAX_DAYS)
    rec["fell"] = live.judge(live.snowfall_windows(w[w.winter.isin(round8.SCORED)], pub, t.second_step()), tuple(live.FELL), live.ECMWF_FELL, t.proto, 8)
    (DATA / "live_replay.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))
    old = a.lessons / "round9.pkl"  # the same chances from the research code, with three satellites
    if old.exists():
        o = pd.read_pickle(old)[[*round4.KEY, "afternoon_9", "noaa_later_run"]].merge(p, on=round4.KEY)
        print("correlation with the research code, NOAA with terrain and ours:", float(np.corrcoef(o.noaa, o.noaa_later_run)[0, 1]), float(np.corrcoef(o.maloti, o.afternoon_9)[0, 1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
