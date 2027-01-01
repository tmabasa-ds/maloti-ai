"""Round 7, as docs/ROUND_7_DESIGN.md says. Two steps, so that the choice is made and committed before the exam is opened.

    python scripts/data/round7_run.py choose --gefs-dir /path/to/gefs --work /tmp/round7
    python scripts/data/round7_run.py exam   --gefs-dir /path/to/gefs --work /tmp/round7
    python scripts/data/round7_run.py rest   --gefs-dir /path/to/gefs --work /tmp/round7

`choose` reads no satellite judge and no winter after 2020, and writes data/practice/round7_choice.json. `exam` needs that file. `rest` runs after the exam and
decides nothing: the exam again at places left out of training, and all 24 winters with each one held out in turn, for the website.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import practice, round3, round4, round5, round6, round7
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402
from round5_run import judge  # noqa: E402

CHOICE, OLD = DATA / "round7_choice.json", round3.CHOSEN


def read_all(names: tuple) -> pd.DataFrame:
    return pd.concat([pd.read_csv(DATA / f"{n}.csv.gz") for n in names], ignore_index=True)


class Data:
    def __init__(self, gefs_dir: str, proto, last: int, taught: int = round7.LAST_TAUGHT, weather: pd.DataFrame | None = None):
        """Everything up to winter `last`. The snow reader is taught by Sentinel-2 up to winter `taught`, 2020 unless asked otherwise.
        `weather` takes the place of the one-day forecasts in `gefs_dir`, and only its winters are kept."""
        def upto(f):
            return f[f.date.astype(str).str[:4].astype(int) <= last].reset_index(drop=True)
        self.proto, self.sites = proto, pd.read_csv(DATA / "sites.csv")
        self.weather = (features(Path(gefs_dir), self.sites) if weather is None else weather).pipe(upto)
        terra, aqua = (upto(read_all((n,))) for n in ("labels", "labels_aqua"))
        if weather is not None:
            held = set(self.weather.date.dt.year)
            terra, aqua = (f[f.date.astype(str).str[:4].astype(int).isin(held)].reset_index(drop=True) for f in (terra, aqua))
        self.d = round3.table(self.sites, terra, self.weather, proto, "wide", aqua)
        with2020 = [upto(read_all(n)) for n in (("labels", "labels_terra_2020"), ("labels_aqua", "labels_aqua_2020"), ("raw_terra", "raw_terra_2020"), ("raw_aqua", "raw_aqua_2020"))]
        teach = read_all(("sentinel2", "sentinel2_teaching"))
        teach = teach[teach.date.str[:4].astype(int) <= taught]
        self.readers = round5.Readers(round4.measured(*with2020, min(s.test_year for s in proto.stages)), teach, proto)
        self.days = round7.past_days(self.weather)

    def table(self, scored: int | None, columns: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
        r = self.readers.read(scored)
        t = round5.with_amount(round4.with_reading(self.d, r, self.sites, self.proto), r, self.weather, self.sites, self.proto)
        t = round7.with_more(round6.with_days(t, r, self.proto), r, self.days, self.sites, self.proto)[["site_id", "date", "winter", "y", *columns]]
        return t.astype({c: "float32" for c in t.select_dtypes("float64") if c != "y"}), r


def choose(a, proto) -> None:
    data = Data(a.gefs_dir, proto, round7.LAST_TAUGHT)
    columns = sorted({"elevation_m", *(c for v in round7.CANDIDATES.values() for c in v)})
    reads = {w: data.table(w, columns) for w in (None, *(w for w in sorted(data.readers.known) if w != 2020))}
    tables = {w: t for w, (t, _) in reads.items()}
    error, kept = {}, None
    for n, cols in round7.CANDIDATES.items():
        p = round4.predict(tables, proto, {n: cols}, names=(), build=round7.build, kinds=("trees",))
        kept = p if kept is None else kept.assign(**{n: p[n]})
        own = p[p.y.notna()]
        error[n] = float(((own[n] - own.y) ** 2).mean())
        print(n, round(error[n], 5), flush=True)
    kept.to_pickle(a.work / "choice.pkl")
    own = kept[kept.y.notna()]
    best = min(error, key=error.get)
    rec = {"schema": "maloti.round7-choice/1", "winters": [int(own.winter.min()), int(own.winter.max())], "mornings": len(own), "error": error, "chosen": best}
    CHOICE.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print("chosen", best)


def exam(a, proto) -> None:
    best = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"]
    data = Data(a.gefs_dir, proto, max(round7.EXAM))
    blends = {best: round7.CANDIDATES[best], **round7.rivals(best)}
    t, _ = data.table(None, sorted({"elevation_m", *practice.MODELS["raw_forecast"], *(c for v in blends.values() for c in v)}))
    p = t.loc[t.winter.isin(round7.EXAM), ["site_id", "date", "winter", "elevation_m", "y"]].copy()
    p[OLD] = round7.sit(data.d, round3.FAIR[OLD], round7.published(proto))
    p["raw_forecast"] = round7.sit(t, practice.MODELS["raw_forecast"], [practice.build("raw_forecast", proto)])
    for n, cols in blends.items():
        p[n] = round7.sit(t, cols, [round7.build(n, proto)])
        print("sat", n, flush=True)
    p.to_pickle(a.work / "exam.pkl")
    u = proto["uncertainty"]
    pairs = [(best, x) for x in (OLD, "raw_forecast", *round7.rivals(best))]
    terra = data.d[["site_id", "date", "y"]].rename(columns={"y": "terra"})
    sentinel = read_all(("sentinel2",))
    judges = {"landsat": read_all(("landsat_exam",)), "sentinel2": sentinel[sentinel.date.str[:4].astype(int) >= min(round7.EXAM)]}
    rec = {"schema": "maloti.round7/1", "chosen": best, "judges": {k: judge(p, v, terra, pairs, u) for k, v in judges.items()}}
    own = p[p.y.notna()].astype({"y": int})
    rec["own_record"] = {"mornings": len(own), "seen": float(own.y.mean()), "said": float(own[best].mean()), "gain": [practice.compare(own, m, x, u["bootstrap_draws"], u["seed"]) for m, x in pairs]}
    rec["conditions"] = {k: {"error": bool(j["gain"][0]["skill_95pct"][0] > 0), "average": bool(abs(j["said"][best] - j["snow"]) < abs(j["said"][OLD] - j["snow"]))} for k, j in rec["judges"].items()}
    rec["passed"] = all(v for c in rec["conditions"].values() for v in c.values())
    (DATA / "round7.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    for k, j in rec["judges"].items():
        print(f"\n{k}: {j['mornings']} mornings, snow {j['snow']:.4f}, said", {m: round(v, 4) for m, v in j["said"].items()})
        for g in j["gain"]:
            print(f"  over {g['against']}: {g['skill']:+.3f} [{g['skill_95pct'][0]:+.3f}, {g['skill_95pct'][1]:+.3f}] {g['winters_better']}/{g['winters']}")
        for q in ("terra_labelled", "terra_blank"):
            print("  ", q, j[q]["mornings"], "snow", round(j[q]["snow"], 3), "said", round(j[q]["said"][OLD], 3), "->", round(j[q]["said"][best], 3))
    print("\nown record", rec["own_record"], "\n", rec["conditions"], "PASSED" if rec["passed"] else "NOT PASSED")


def _far(job) -> tuple[pd.Index, str, np.ndarray]:
    t, held, near, name, cols, model = job
    q = t[~t.site_id.isin(near) | (t.site_id.isin(held) & t.winter.isin(round7.EXAM))]
    at = q[q.winter.isin(round7.EXAM)]
    p = pd.Series(round7.sit(q, cols, [model]), index=at.index)[at.site_id.isin(held).to_numpy()]
    return p.index, name, p.to_numpy()


def rest(a, proto) -> None:
    best = json.loads(CHOICE.read_text(encoding="utf-8"))["chosen"]
    blends = {best: round7.CANDIDATES[best], **round7.rivals(best)}
    columns = sorted({"elevation_m", *practice.MODELS["raw_forecast"], *(c for v in blends.values() for c in v)})
    data = Data(a.gefs_dir, proto, max(round7.EXAM))
    t, _ = data.table(None, columns)
    km, region = pd.DataFrame(round3.distances(data.sites), index=data.sites.site_id, columns=data.sites.site_id), practice.regions(data.sites)
    models = {n: round7.build(n, proto) for n in blends} | {"raw_forecast": practice.build("raw_forecast", proto)}
    groups = [region.index[region == r] for r in sorted(region.unique())]
    jobs = [(t[["site_id", "winter", "y", *cols]], held, km.index[km[held].min(axis=1) <= 15], n, cols, models[n])
            for n, cols in {**blends, "raw_forecast": practice.MODELS["raw_forecast"]}.items() for held in groups]
    far = t.loc[t.winter.isin(round7.EXAM), ["site_id", "date", "winter", "elevation_m", "y"]].copy()
    with ProcessPoolExecutor(4) as ex:
        for index, name, p in ex.map(_far, jobs):
            far.loc[index, name] = p
            print("far", name, flush=True)
    far.to_pickle(a.work / "far.pkl")
    del jobs, t
    data = Data(a.gefs_dir, proto, max(round7.EXAM), max(round7.EXAM))
    tables = {w: data.table(w, columns)[0] for w in (None, *(w for w in sorted(data.readers.known) if w != 2020))}
    round4.predict(tables, proto, blends, build=round7.build, kinds=("trees",)).to_pickle(a.work / "every.pkl")
    print("done")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["choose", "exam", "rest"])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    np.random.seed(0)
    {"choose": choose, "exam": exam, "rest": rest}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
