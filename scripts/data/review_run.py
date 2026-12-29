"""The checks behind docs/HOSTILE_REVIEW.md. Needs the --work folder of round7_run.py (exam, rest). Development winters only.

    python scripts/data/review_run.py rival --gefs-dir /path/to/gefs --work /tmp/round7   (the tougher rival in the exam)
    python scripts/data/review_run.py every --gefs-dir /path/to/gefs --work /tmp/round7   (and in all 24 winters; set OMP_NUM_THREADS=1)
    python scripts/data/review_run.py stand --gefs-dir /path/to/gefs --work /tmp/round7   (images a day late, and Aqua alone)
    python scripts/data/review_run.py reports                                             (the snow record against storms people wrote down)

These steps came after the exam of round 7 had been read. They judge the claims made from it and choose nothing.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import practice, review, round3, round4, round7
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from round7_run import DATA, ROOT, Data, _far, read_all  # noqa: E402

RIVAL, MODEL = review.TERRAIN_RIVAL, "alike"
COLUMNS = review.RIVAL_COLUMNS[RIVAL]


def rival(a, proto) -> None:
    data = Data(a.gefs_dir, proto, max(round7.EXAM))
    t, _ = data.table(None, COLUMNS)
    exam = pd.read_pickle(a.work / "exam.pkl")
    if not (exam.index == t.index[t.winter.isin(round7.EXAM)]).all():
        raise SystemExit("Rows are out of step")
    exam[RIVAL] = round7.sit(t, COLUMNS, [round7.build(RIVAL, proto)])
    exam.to_pickle(a.work / "exam_review.pkl")
    print("exam", flush=True)
    far, region = pd.read_pickle(a.work / "far.pkl"), practice.regions(data.sites)
    km = pd.DataFrame(round3.distances(data.sites), index=data.sites.site_id, columns=data.sites.site_id)
    for r in sorted(region.unique()):
        held = region.index[region == r]
        index, _, p = _far((t, held, km.index[km[held].min(axis=1) <= 15], RIVAL, COLUMNS, round7.build(RIVAL, proto)))
        far.loc[index, RIVAL] = p
    far.to_pickle(a.work / "far_review.pkl")
    print("far", flush=True)


def every(a, proto) -> None:
    data = Data(a.gefs_dir, proto, max(round7.EXAM), max(round7.EXAM))
    tables = {w: data.table(w, COLUMNS)[0] for w in (None, *(w for w in sorted(data.readers.known) if w != 2020))}
    p = round4.predict(tables, proto, {RIVAL: COLUMNS}, names=(), build=round7.build, kinds=("trees",), workers=a.workers)
    old = pd.read_pickle(a.work / "every.pkl")
    if not (p[round4.KEY].to_numpy() == old[round4.KEY].to_numpy()).all():
        raise SystemExit("Rows are out of step")
    old.assign(**{RIVAL: p[RIVAL].to_numpy()}).to_pickle(a.work / "every_review.pkl")
    print("every", flush=True)


def aqua_alone(data: Data) -> None:
    """Every satellite input from Aqua only, which crosses in the early afternoon as VIIRS does. Aqua's winters start in 2003."""
    since = round3.AQUA_FROM
    aqua, data.weather = read_all(("labels_aqua",)), data.weather[data.weather.date.dt.year >= since]
    data.d = round3.table(data.sites, aqua[aqua.date.str[:4].astype(int) >= since], data.weather, data.proto, "wide", None)
    r = data.readers
    r.day = r.day[r.day.date.dt.year >= since]
    r.inputs, r.winter = [c for c in r.inputs if c.startswith(("a_", "ra_"))], r.day.date.dt.year.to_numpy()
    data.days = round7.past_days(data.weather)


def stand(a, proto) -> None:
    """The model trained again with worse images, scored on the same mornings against the same truth."""
    exam = pd.read_pickle(a.work / "exam_review.pkl")
    truth = Data(a.gefs_dir, proto, max(round7.EXAM)).table(None, [])[0][[*round4.KEY, "y"]]
    cols = round7.CANDIDATES[MODEL]
    for name, plan in {"day_late": review.late(proto, 1), "aqua_alone": proto}.items():
        data = Data(a.gefs_dir, plan, max(round7.EXAM))
        if name == "aqua_alone":
            aqua_alone(data)
        t = data.table(None, sorted({"elevation_m", *cols}))[0].drop(columns="y").merge(truth, on=round4.KEY, how="left", validate="1:1")
        p = t.loc[t.winter.isin(round7.EXAM), round4.KEY].assign(**{name: round7.sit(t, cols, [round7.build(MODEL, proto)])})
        exam = exam.merge(p, on=round4.KEY, how="left", validate="1:1")
        print(name, int(exam[name].isna().sum()), "mornings without a chance", flush=True)
    u, sentinel = proto["uncertainty"], read_all(("sentinel2",))
    judges = {"sentinel2": sentinel[sentinel.date.str[:4].astype(int) >= min(round7.EXAM)], "landsat": read_all(("landsat_exam",))}
    rec: dict = {"schema": "maloti.review-stand-ins/1", "against": RIVAL}
    for k, v in judges.items():
        q = round3.referee(exam.dropna(subset=["day_late", "aqua_alone"]), v)
        base = float(((q[MODEL] - q.y) ** 2).mean())
        rec[k] = {"mornings": len(q), "snowy": int(q.y.sum()), "full": review.compare(q, MODEL, RIVAL, u["bootstrap_draws"], u["seed"])}
        rec[k] |= {n: {"more_error": float(((q[n] - q.y) ** 2).mean() / base - 1), "gain": review.compare(q, n, RIVAL, u["bootstrap_draws"], u["seed"])} for n in ("day_late", "aqua_alone")}
    (DATA / "review_stand_ins.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(rec, indent=1))


STRONG = "heavy|good|road|closed|stuck|cm|deep|blanket|major"


def reports(a, proto) -> None:
    """The snow record against people. For each storm somebody wrote down, does the record show snow at 5 or more sites within 3 days?
    Set after the record existed, and some of the logs may themselves lean on satellite pictures, so it is a first check and not proof."""
    r = pd.read_csv(ROOT / "data" / "events" / "snowfall_dates.csv", parse_dates=["first", "last"])
    r = r[(r.kind != "satellite") & r["first"].dt.month.between(*proto["endpoint"]["season_months"])]
    snow = pd.read_csv(DATA / "snow_reading.csv.gz", parse_dates=["date"]).pivot(index="date", columns="site_id", values="snow")

    def shown(day):
        near = snow[(snow.index >= day) & (snow.index <= day + pd.Timedelta(days=3))]
        return np.nan if near.notna().any().sum() < 20 else float((near == 1).any().sum() >= 5)

    def tally(days):
        v = pd.Series([shown(d) for d in days], dtype=float).dropna()
        return {"days": len(v), "shown": round(float(v.mean()), 4)}
    note = r.note.fillna("").str.contains(STRONG, case=False).groupby(r["first"]).any()
    note = note[note.index.year.isin(snow.index.year)]
    beside = {d for x in r.itertuples() for d in pd.date_range(x.first - pd.Timedelta(days=5), x.last + pd.Timedelta(days=5))}
    quiet = [d for d in snow.index if d.year >= 2013 and d not in beside]
    rec = {"schema": "maloti.review-reports/1", "strong": tally(note.index[note]), "other": tally(note.index[~note]), "all_days": tally(snow.index), "quiet_days": tally(quiet)}
    (DATA / "review_reports.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(rec)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["rival", "every", "stand", "reports"])
    ap.add_argument("--gefs-dir")
    ap.add_argument("--work", type=Path)
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    np.random.seed(0)
    {"rival": rival, "every": every, "stand": stand, "reports": reports}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
