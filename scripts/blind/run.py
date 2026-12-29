"""The blind test, as docs/BLIND_TEST.md says.

    python scripts/blind/run.py teach --gefs-dir G --out models/blind                       (2000 to 2024, done before any test image is opened)
    python scripts/blind/run.py score --gefs-dir F --ecmwf-dir F --images I --work W        (once)

A rehearsal on winters already used: teach with --last 2022 into another folder, then score with --models that folder and --winters 2023 2024.
I holds labels_terra, labels_aqua, raw_terra, raw_aqua, sentinel2 and landsat, each .csv.gz. Without --images the files in data/practice are used.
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

from maloti import ai_weather as aw
from maloti import blind, live, mountain, round3, snowfall
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from practice_run import DATA, ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts" / "live"))
from daily import GROUNDS  # noqa: E402

FILES = {"labels_terra": "labels", "labels_aqua": "labels_aqua", "raw_terra": "raw_terra", "raw_aqua": "raw_aqua", "sentinel2": "sentinel2", "landsat": "landsat_exam"}
RESULT = DATA / "blind_test.json"


def teach(a, proto) -> None:
    from round7_run import Data

    data = Data(str(a.gefs_dir), proto, a.last, a.last)
    t, _ = data.table(None, sorted({c for v in blind.COLUMNS.values() for c in v}))
    print(int(t.y.notna().sum()), "mornings, winters", t.winter.min(), "to", t.winter.max(), "| reader taught by", sorted(int(w) for w in data.readers.known), flush=True)
    made = {"python": platform.python_version(), **{m.__name__: m.__version__ for m in (np, pd, scipy, sklearn)}}
    print(json.dumps(blind.save(blind.teach(t, data.readers, proto, a.last), a.out, {"made_with": made}), indent=1))


def images(a) -> dict[str, pd.DataFrame]:
    got = {n: pd.read_csv(a.images / f"{n}.csv.gz" if a.images else DATA / f"{f}.csv.gz") for n, f in FILES.items()}
    got = {n: f[f.date.str[:4].astype(int).isin(a.winters)].reset_index(drop=True) for n, f in got.items()}
    for n, f in got.items():
        print(n, f.groupby(f.date.str[:4]).date.nunique().to_dict(), "days", flush=True)
        if set(f.date.str[:4].astype(int)) != set(a.winters):
            raise SystemExit(f"{n}: a winter is missing")
    return got


def score(a, proto) -> None:
    if set(a.winters) & set(blind.WINTERS):
        if RESULT.exists():
            raise SystemExit("The blind test has been run. It is run once.")
        if not all(blind.may_read(w) for w in a.winters) or a.models != blind.FROZEN or tuple(a.winters) != blind.WINTERS:
            raise SystemExit("Not the planned run")
    a.work.mkdir(parents=True, exist_ok=True)
    u, sites, got = proto["uncertainty"], pd.read_csv(DATA / "sites.csv"), images(a)
    oro = pd.read_csv(DATA / "gefs_orography.csv", index_col=0).to_numpy()
    weather = pd.concat([mountain.season_features(a.gefs_dir / f"gefs_{w}.npz", sites, oro) for w in a.winters], ignore_index=True)
    p, read = blind.chances(blind.load(a.models), weather, {k: got[k] for k in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua")}, sites, proto)

    taught, _ = live.load(ROOT / "models" / "live")
    ground = {s: pd.read_csv(DATA / f"{g}_orography.csv", index_col=0).to_numpy() for s, g in GROUNDS.items()}

    def agencies(w: int) -> pd.DataFrame:
        ecmwf = {s: aw.load(a.ecmwf_dir / f"{f}_{w}.npz", test_winters=True) for s, f in (("ecmwf", "ifs"), ("ecmwf_ens", "ens"))}
        return blind.agencies(taught, weather[weather.date.dt.year == w].reset_index(drop=True), ecmwf, sites, ground)
    days = pd.concat([agencies(w) for w in a.winters], ignore_index=True)
    p = p.merge(days[[*live.KEY, "ecmwf", "ecmwf_ens"]], on=live.KEY, how="left", validate="1:1")
    p.to_pickle(a.work / "chances.pkl")
    days.to_pickle(a.work / "agencies.pkl")
    read.to_pickle(a.work / "readings.pkl")

    rivals = [*blind.PASS_RIVALS, blind.AS_IT_COMES, blind.NO_TERRAIN]
    judges = {"own_record": p[p.y.notna()].astype({"y": int}), "sentinel2": round3.referee(p, got["sentinel2"]), "landsat": round3.referee(p, got["landsat"])}
    rec: dict = {"schema": "maloti.blind-test/1", "winters": a.winters, "model": json.loads((a.models / "model.json").read_text(encoding="utf-8"))["sha256"],
                 "judges": {k: blind.judge(q, rivals, u) for k, q in judges.items()}}
    rec["verdict"] = blind.verdict(rec["judges"]["own_record"], rec["judges"]["sentinel2"])
    rec["ecmwf"] = {k: blind.judge(q.dropna(subset=["ecmwf", "ecmwf_ens"]), ["ecmwf", "ecmwf_ens"], u) for k, q in judges.items()}
    w = {"sentinel2": snowfall.windows(snowfall.looks_sentinel(got["sentinel2"]), snowfall.SENTINEL_MAX_DAYS), "own_record": snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS)}
    fell = {k: live.snowfall_windows(v, days, taught.second_step()).rename(columns={"maloti": blind.MODEL}) for k, v in w.items()}
    rec["snowfall"] = {k: blind.judge(v, [*live.ECMWF_FELL, "noaa"], u) for k, v in fell.items()}
    out = RESULT if set(a.winters) == set(blind.WINTERS) else a.work / "rehearsal.json"
    out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for part, js in (("lying snow", rec["judges"]), ("lying snow, ECMWF", rec["ecmwf"]), ("snowfall", rec["snowfall"])):
        for k, j in js.items():
            print(f"\n{part}, {k}: {j['mornings']} rows, {j['snowy']} snowy on {j['snowy_days']} days, seen {j['seen']:.4f}, said {j['said'][blind.MODEL]:.4f}")
            for r, g in j["over"].items():
                lo, hi = g["difference_95pct"]
                print(f"  over {r}: {g['removed']:+.1%} [{g['removed_95pct'][0]:+.1%}, {g['removed_95pct'][1]:+.1%}] difference {g['difference']:.5f} [{lo:.5f}, {hi:.5f}]",
                      {y: round(v["removed"][r], 3) for y, v in j["by_winter"].items()})
    print("\nVERDICT:", rec["verdict"].upper())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["teach", "score"])
    ap.add_argument("--gefs-dir", type=Path, required=True)
    ap.add_argument("--ecmwf-dir", type=Path)
    ap.add_argument("--images", type=Path)
    ap.add_argument("--models", type=Path, default=blind.FROZEN)
    ap.add_argument("--work", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--last", type=int, default=blind.LAST_TAUGHT)
    ap.add_argument("--winters", type=int, nargs="+", default=list(blind.WINTERS))
    a = ap.parse_args(argv)
    np.random.seed(0)
    {"teach": teach, "score": score}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
