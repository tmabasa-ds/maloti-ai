"""One afternoon's outlook for tomorrow morning, made only from files that exist by then: VIIRS and NOAA's forecast. No MODIS.

    python scripts/data/outlook_run.py train --gefs-dir /path/to/gefs --model outlook.pkl
    python scripts/data/outlook_run.py day --day 2024-07-09 --model outlook.pkl --later later/gefs_2024.npz --out outlook.csv

`train` learns from the winters up to 2022, as in docs/ROUND_8_DESIGN.md, so 2023 and 2024 can be rehearsed fairly. `day` drops every
VIIRS pass and every forecast run after the afternoon before `--day`, and downloads that afternoon's passes afresh. A rehearsal: it is
not a live service, and it refuses the test winters.
"""
from __future__ import annotations

import argparse
import json
import pickle
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import mountain, review, round7, round8
from maloti.protocol import load_protocol
from maloti.providers import gefs

sys.path.insert(0, str(Path(__file__).parent))
from round7_run import DATA, ROOT, Data, read_all  # noqa: E402

PROTO = review.late(load_protocol(ROOT / "protocol" / "protocol.json"), -1)


def train(a) -> None:
    data = Data(a.gefs_dir, PROTO, round8.LAST_TRAINED, round8.LAST_TRAINED)
    t, _ = data.table(None, round8.EYES)
    t = t[t.y.notna()]
    with open(a.model, "wb") as f:
        pickle.dump({"eyes": round7.build("eyes", PROTO).fit(t[round8.EYES], t.y.astype(int)), "trained_to": int(t.winter.max())}, f)
    everything = Data(a.gefs_dir, PROTO, max(round8.SCORED), max(round8.SCORED)).readers
    for w in round8.SCORED:  # what the MODIS reader made of the other winters, to teach the VIIRS reader (docs/ROUND_9_DESIGN.md)
        r = everything.read(w)
        r[r.date.dt.year.ge(2022) & (r.date.dt.year != w)].to_pickle(a.model.with_suffix(f".lessons_{w}.pkl"))
    print(len(t), "mornings, winters up to", t.winter.max())


def cut(path: Path, last_run: pd.Timestamp, out: Path) -> Path:
    """The forecast file as it stood that afternoon: no run after `last_run`."""
    with np.load(path) as z:
        meta, data = json.loads(str(z["meta"])), {k: z[k] for k in gefs.SHAPES}
    keep = pd.to_datetime(meta["runs"]) <= last_run
    if pd.to_datetime(meta["runs"])[keep].max() != last_run:
        raise SystemExit(f"No forecast run for {last_run:%Y-%m-%d}")
    meta["runs"] = [r for r, k in zip(meta["runs"], keep, strict=True) if k]
    np.savez(out, meta=json.dumps(meta), **{k: v[keep] for k, v in data.items()})
    return out


def day(a) -> None:
    start, day, sites = time.time(), pd.Timestamp(a.day), pd.read_csv(DATA / "sites.csv")
    if day.year not in round8.SCORED:
        raise SystemExit("Only 2023 and 2024 can be rehearsed. 2025 and 2026 are test winters.")
    eve = day - pd.Timedelta(days=1)
    seen = read_all(("viirs_raw",)).astype({"pass_utc": str})
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [subprocess.Popen([sys.executable, str(Path(__file__).parent / "viirs_raw.py"), "--sat", s, "--day", f"{eve:%Y-%m-%d}", "--out", f"{tmp}/{s}.csv"]) for s in ("snpp", "n20", "n21")]
        if any([j.wait() for j in jobs]):
            print("a satellite gave nothing that day", flush=True)
        new = [pd.read_csv(f) for f in Path(tmp).glob("*.csv")]
        got = time.time() - start
        weather = mountain.season_features(cut(a.later, eve, Path(tmp) / "gefs.npz"), sites, pd.read_csv(DATA / "gefs_orography.csv", index_col=0).to_numpy())
    # other winters teach the reader; this winter gives only what was measured before that afternoon
    past = seen[(seen.date.str[:4] != a.day[:4]) | (seen.date < f"{eve:%Y-%m-%d}")]
    reader = round8.ViirsReader(pd.concat([past, *new], ignore_index=True), read_all(("sentinel2", "sentinel2_teaching")), PROTO, pd.read_pickle(a.model.with_suffix(f".lessons_{day.year}.pkl")))
    read = reader.read(day.year)
    q = round8.inputs(round8.first_rows(weather, sites), read, weather, round7.past_days(weather), sites, PROTO, round8.EYES)
    q = q[q.date == day]
    with open(a.model, "rb") as f:
        q = q.assign(chance=pickle.load(f)["eyes"].predict_proba(q[round8.EYES])[:, 1].round(4))
    q[["site_id", "date", "chance"]].to_csv(a.out, index=False)
    print(f"{day:%d %B %Y}: {len(q)} sites, {sum(map(len, new))} site passes fetched in {got:.0f} s, all done in {time.time() - start:.0f} s, "
          f"highest chance {q.chance.max():.0%}, {(q.chance >= 0.5).sum()} sites at 50% or more")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["train", "day"])
    ap.add_argument("--gefs-dir")
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--day")
    ap.add_argument("--later", type=Path, help="this winter's forecasts from gefs_later.py")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    np.random.seed(0)
    {"train": train, "day": day}[a.step](a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
