"""Teach the models of the live winter on every development winter, 2000 to 2024 without 2020, with nothing chosen again.

    python scripts/live/teach.py --gefs-dir G --ecmwf-dir E --out models/

G holds gefs_YYYY.npz, E ifs_ and ens_YYYY.npz. Writes model.pkl.xz and model.json (its fingerprint, the library versions, the second step's numbers).
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from round7_run import DATA, ROOT, Data, read_all  # noqa: E402
from snowfall2_run import ENS, IFS, NOAA, _ground, _joined  # noqa: E402

from maloti import ecmwf_rival, live, review, round7, round8, snowfall, snowfall2  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

LAST = 2024
SNOWFALL = {"noaa": (snowfall2.FULL, ["full"], NOAA), "taught": (snowfall2.PLAIN, ["noaa", "ecmwf"], NOAA), "ecmwf_own": (snowfall2.PLAIN, ["ecmwf"], IFS),
            "ecmwf_ens_own": (snowfall2.ENSEMBLE, ["ecmwf_ens"], ENS), "ecmwf_ens_taught": (snowfall2.PLAIN, ["noaa", "ecmwf_ens"], NOAA)}


def teach(gefs_dir: Path, ecmwf_dir: Path, last: int = LAST) -> live.Taught:
    """`last` is the last winter learned from. Anything but 2024 is for checking this code on winters it did not see."""
    proto = review.late(load_protocol(ROOT / "protocol" / "protocol.json"), -1)
    data = Data(str(gefs_dir), proto, last, last)
    columns = {"maloti": round8.EYES, "noaa": review.RIVAL_COLUMNS[review.TERRAIN_RIVAL], "satellite": round8.SATELLITE}
    t, read = data.table(None, sorted({c for v in columns.values() for c in v}))
    known = t[t.y.notna()]
    cover = {n: (c, [round7.build(n, proto).fit(known[c], known.y.astype(int))]) for n, c in columns.items()}
    print("our models,", len(known), "mornings, winters to", known.winter.max(), flush=True)
    g = json.loads((DATA / "ai_weather1_grounds.json").read_text())
    season = {"full": snowfall.daily(data.weather, data.sites)}
    for name, source, years, folder in (("noaa", "gefs", NOAA, gefs_dir), ("ecmwf", "ifs", IFS, ecmwf_dir), ("ecmwf_ens", "ens", ENS, ecmwf_dir)):
        season[name] = pd.concat([_joined([folder / f"{source}_{y}.npz"], data.sites, _ground(g[source]["ground"])) for y in years if y <= last], ignore_index=True)
    for name, source in (("ecmwf", "ifs"), ("ecmwf_ens", "ens")):
        c, d = ecmwf_rival.columns(source), season[name].merge(known[[*live.KEY, "y"]], on=live.KEY, validate="1:1")
        line = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=proto["models"]["logistic"]["C"]))
        cover[name] = (c, [round7.build("alike", proto).fit(d[c], d.y.astype(int)), line.fit(d[c], d.y.astype(int))])
        print(name, len(d), "mornings", flush=True)
    season = {k: snowfall2.ready(v) for k, v in season.items()}
    record = snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS)
    fell = {n: snowfall2.TwoSteps(c, proto).fit([season[s] for s in learn], record, {y for y in years if y <= last}) for n, (c, learn, years) in SNOWFALL.items()}
    print("snowfall models done", flush=True)
    passes = read_all(("viirs_raw",))
    passes, lessons = passes[passes.date.str[:4].astype(int) <= last], read[read.date.dt.year >= 2022]
    sentinel = read_all(("sentinel2", "sentinel2_teaching"))
    reader = round8.ViirsReader(passes, sentinel[sentinel.date.str[:4].astype(int) <= last], proto, lessons)
    return live.Taught(reader.models(), reader.inputs, cover, fell, proto)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", type=Path, required=True)
    ap.add_argument("--ecmwf-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--last", type=int, default=LAST)
    a = ap.parse_args(argv)
    if a.last > LAST:
        raise SystemExit("2025 and 2026 are test winters. Nothing learns from them.")
    np.random.seed(0)
    t = teach(a.gefs_dir, a.ecmwf_dir, a.last)
    versions = {"python": platform.python_version(), **{m.__name__: m.__version__ for m in (np, pd, scipy, sklearn)}}
    live.save(t, a.out, {"winters_to": a.last, "made_with": versions})
    print((a.out / "model.json").read_text(), round((a.out / "model.pkl.xz").stat().st_size / 1e6, 1), "MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
