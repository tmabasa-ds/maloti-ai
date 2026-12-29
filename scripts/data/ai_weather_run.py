"""Score AI, NOAA and ECMWF forecasts, and our own models, as docs/AI_WEATHER_1_DESIGN.md says.

    python scripts/data/ai_weather_run.py grounds --archive /tmp/ai --gefs-dir /tmp/gefs --work /tmp/ai
    python scripts/data/ai_weather_run.py ours    --archive /tmp/ai --gefs-dir /tmp/gefs --work /tmp/ai
    python scripts/data/ai_weather_run.py score   --archive /tmp/ai --gefs-dir /tmp/gefs --work /tmp/ai

`grounds` looks at the weather only. `ours` makes our Snowfall 1 exam chances again. `score` needs both and round 7's exam.pkl in --work.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import round7, snowfall
from maloti.protocol import load_protocol
from maloti.providers import ai_weather as archive

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT  # noqa: E402
from round7_run import Data, read_all  # noqa: E402

GROUNDS, RESULT = DATA / "ai_weather1_grounds.json", DATA / "ai_weather1.json"
OROGRAPHY = ("gefs", "gfs", "ecmwf")
RECENT, OURS_TRAIN = (2022, 2023, 2024), 2020


def files(a) -> dict[str, list[Path]]:
    every = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024)
    return {"gefs": [a.gefs_dir / f"gefs_{y}.npz" for y in every], **{s: [a.archive / f"{s}_{y}.npz" for y in ys if (a.archive / f"{s}_{y}.npz").exists()] for s, ys in archive.SOURCES.items()}}


def ground(name: str) -> np.ndarray:
    return pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()


def grounds(a, proto) -> None:
    rec = {}
    for s, fs in files(a).items():
        temp = np.concatenate([aw.load(f)["temp"].mean(axis=(1, 2)) for f in fs])
        fit = {g: aw.scatter(temp, ground(g)) for g in OROGRAPHY}
        rec[s] = {"winters": [int(f.stem[-4:]) for f in fs], "scatter_k": fit, "ground": min(fit, key=fit.get)}
        print(s, rec[s])
    GROUNDS.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")


def ours(a, proto) -> None:
    data = Data(str(a.gefs_dir), proto, max(round7.EXAM))
    d, read = snowfall.daily(data.weather, data.sites), data.readers.read(None)
    record = snowfall.windows(snowfall.looks_read(read), snowfall.MAX_DAYS)
    at = np.flatnonzero(d.winter.isin(round7.EXAM))
    p = snowfall.chances(d, record[record.winter < OURS_TRAIN], snowfall.CANDIDATES["blend_days"], ("linear", "trees"), proto, at)
    d.iloc[at][[*snowfall.KEY, "winter"]].assign(ours=p).to_pickle(a.work / "ours.pkl")
    record.to_pickle(a.work / "record.pkl")
    read.to_pickle(a.work / "read.pkl")
    own = snowfall.score_windows(record[record.winter.isin(round7.EXAM)], d.assign(k=1), d[[]].assign(ours=np.nan).pipe(lambda x: x.assign(ours=pd.Series(p, index=d.index[at]))))
    print("our exam again:", len(own), "windows, expected", round(own.ours.sum(), 1), "seen", int(own.y.sum()))


def score(a, proto) -> None:
    chosen, sites = json.loads(GROUNDS.read_text(encoding="utf-8")), pd.read_csv(DATA / "sites.csv")
    record, read = pd.read_pickle(a.work / "record.pkl"), pd.read_pickle(a.work / "read.pkl")
    seen = snowfall.looks_sentinel(read_all(("sentinel2",)))
    s2 = snowfall.windows(seen, snowfall.SENTINEL_MAX_DAYS)
    raw = {s: [aw.load(f) for f in fs] for s, fs in files(a).items() if fs}

    def table(s: str, winters, wet=False) -> pd.DataFrame:
        return pd.concat([aw.to_sites(f, ground(chosen[s]["ground"]), sites, wet) for f in raw[s] if f["runs"].year[0] in winters], ignore_index=True)

    def windows(names, pairs, winters, extra=None, wet=False, by="winter", judge=None) -> dict:
        d = aw.daily({s: table(s, winters, wet) for s in names})
        inputs = {s: [f"{s}_snow_log"] for s in names} | (extra or {})
        w = record[record.winter.isin(winters)]
        scored = w if judge is None else judge[judge.winter.isin(winters)]
        return aw.report(aw.held_out(d, w, scored, inputs, proto, by), pairs, proto)

    def mornings(names, pairs, winters) -> dict:
        d = aw.daily({s: table(s, winters) for s in names})
        return aw.report(aw.cover(d, read, {s: [f"{s}_snow_log", f"{s}_pack_log"] for s in names}, proto), pairs, proto, ranks=False)

    rec = {"schema": "maloti.ai-weather1/1", "grounds": chosen}
    main = [("graphcast_gfs", "gfs"), ("graphcast_gfs", "gefs")]
    both = {"gefs_and_ai": ["gefs_snow_log", "graphcast_gfs_snow_log"]}
    names = [s for s in ("graphcast_gfs", "gfs", "gefs", "graphcast_ifs", "ifs", "ens") if s in raw and set(RECENT) <= set(chosen[s]["winters"])]
    rec["q1"] = windows(["graphcast_gfs", "gfs", "gefs"], [*main, ("gefs_and_ai", "gefs")], RECENT, both)
    g = rec["q1"]["gain"][:2]
    rec["ai_beats_noaa"] = "yes" if all(x["clear"] for x in g) else "no" if all(x["clearly_worse"] for x in g) else "not shown"
    rec["q1_all_forecasts"] = windows(names, [
        *main, *[("graphcast_gfs", s) for s in names if s in ("ifs", "ens", "graphcast_ifs")], *[(s, "gefs") for s in names if s in ("graphcast_ifs", "ifs", "ens", "gfs")]], RECENT)
    rec["q1_sentinel2"] = windows(["graphcast_gfs", "gfs", "gefs"], main, RECENT, judge=s2)
    rec["q1_wet_bulb"] = windows(["graphcast_gfs", "gfs", "gefs"], main, RECENT, wet=True)
    rec["q1_snow_cover"] = mornings(["graphcast_gfs", "gfs", "gefs"], main, RECENT)
    if a.only_q1:  # ECMWF's 2023 winter was still downloading when question 1 was ready
        return show(rec)
    rec["q2"] = {}
    for s in ("ifs", "ens"):
        w = chosen[s]["winters"]
        rec["q2"][s] = windows([s, "gefs"], [(s, "gefs")], w)
        rec["q2"][f"{s}_sentinel2"] = windows([s, "gefs"], [(s, "gefs")], w, judge=s2)
        rec["q2"][f"{s}_snow_cover"] = mornings([s, "gefs"], [(s, "gefs")], w)
    rec["q3"] = q3(a, proto, chosen, table, record, s2, read)
    m24 = [s for s in ("aifs", "graphcast_gfs", "graphcast_ifs", "gfs", "gefs", "ifs", "ens") if s in raw and 2024 in chosen[s]["winters"]]
    rec["winter_2024"] = windows(m24, [("aifs", s) for s in m24[1:]], (2024,), by="month")
    RESULT.write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    show(rec)


def q3(a, proto, chosen, table, record, s2, read) -> dict:
    """Our models against ECMWF on 2021 to 2024, every curve fitted before 2020."""
    ours_daily, alike = pd.read_pickle(a.work / "ours.pkl"), pd.read_pickle(a.work / "exam.pkl")
    judged, chances, covers = {}, None, None
    for s in ("ifs", "ens"):
        w = chosen[s]["winters"]
        d = aw.daily({s: table(s, w)})
        past, at = record[record.winter.isin(w) & (record.winter < OURS_TRAIN)], np.flatnonzero(d.winter.isin(round7.EXAM))
        p = d.iloc[at][snowfall.KEY].assign(**{s: snowfall.chances(d, past, [f"{s}_snow_log"], ("linear",), proto, at)})
        c = aw.cover(d, read, {s: [f"{s}_snow_log", f"{s}_pack_log"]}, proto, tuple(x for x in w if x < OURS_TRAIN))[[*snowfall.KEY, s]]
        chances = p if chances is None else chances.merge(p, on=snowfall.KEY)
        covers = c if covers is None else covers.merge(c, on=snowfall.KEY)
    d = ours_daily.merge(chances, on=snowfall.KEY, validate="1:1").sort_values(snowfall.KEY, ignore_index=True)
    pairs = [("ours", "ifs"), ("ours", "ens")]
    for name, w in {"snowfall": record, "snowfall_sentinel2": s2}.items():
        judged[name] = aw.report(snowfall.score_windows(w[w.winter.isin(round7.EXAM)], d, d[["ours", "ifs", "ens"]]), pairs, proto, ranks=False)
    m = alike[alike.y.notna()][[*snowfall.KEY, "winter", "y", "alike"]].rename(columns={"alike": "ours"}).merge(covers, on=snowfall.KEY).astype({"y": int})
    judged["snow_cover"] = aw.report(m, pairs, proto, ranks=False)
    # Added after the scores were seen, decides nothing: ECMWF's curves fitted on the exam winters themselves, so its level is right by construction.
    told = aw.daily({s: table(s, round7.EXAM) for s in ("ifs", "ens")}).merge(ours_daily[[*snowfall.KEY, "ours"]], on=snowfall.KEY).sort_values(snowfall.KEY, ignore_index=True)
    w, row, which = snowfall.days_of(record[record.winter.isin(round7.EXAM)], told)
    for s in ("ifs", "ens"):
        x = told[[f"{s}_snow_log"]].to_numpy("float32")
        told[s] = snowfall.fit(x[row], which, w.fell.to_numpy(), "linear", proto).predict_proba(x)[:, 1]
    for name, w in {"told_snowfall": record, "told_snowfall_sentinel2": s2}.items():
        judged[name] = aw.report(snowfall.score_windows(w[w.winter.isin(round7.EXAM)], told, told[["ours", "ifs", "ens"]]), pairs, proto, ranks=False)
    for k in ("snowfall", "snow_cover"):
        judged[f"{k}_beats_ecmwf"] = all(g["clear"] for g in judged[k]["gain"])
    return judged


def show(rec: dict, path: str = "") -> None:
    for k, v in rec.items():
        if isinstance(v, dict) and "gain" in v:
            print(f"\n{path}{k}: {v['n']} cases, {v['snow']} snowy on {v['dates']} dates, winters {v['winters']}\n   error", {n: round(e, 5) for n, e in v["error"].items()},
                  "\n   ranking", {n: round(e, 3) for n, e in v.get("ranking", {}).items()}, "\n   expected", {n: round(e) for n, e in v["expected"].items()})
            for g in v["gain"]:
                print(f"   {g['model']} over {g['against']}: {g['skill']:+.3f} winters {np.round(g['skill_95pct'], 3)} weeks {np.round(g['skill_95pct_weeks'], 3)} "
                      f"{g['winters_better']}/{g['winters']}", "CLEARLY BETTER" if g["clear"] else "CLEARLY WORSE" if g["clearly_worse"] else "")
        elif isinstance(v, dict) and k != "grounds":
            show(v, f"{path}{k}.")
        elif not isinstance(v, (dict, list)):
            print(f"\n{path}{k}: {v}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["grounds", "ours", "score"])
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--gefs-dir", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--only-q1", action="store_true")
    a = ap.parse_args(argv)
    {"grounds": grounds, "ours": ours, "score": score}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
