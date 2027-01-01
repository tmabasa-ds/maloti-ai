"""A second opinion for the circles of the map two and three days ahead: ECMWF's forecast and the air above the mountains beside what the circles
already know (docs/SNOW_MAP_FRESH_DESIGN.md).

    python scripts/map/fresh.py table --lead 2 ...      the sites' inputs, 2016 to 2024 -> W/fresh_table2.pkl
    python scripts/map/fresh.py building --lead 2 ...   each winter left out in turn -> data/map/fresh_building_2.json
    python scripts/map/fresh.py teach --lead 2 ...      -> models/map/fresh_2.pkl.xz
    python scripts/map/fresh.py chances --lead 2 ...    2025 and 2026 at every place -> W/fresh2_YYYY.pkl
    python scripts/map/fresh.py score ...               once -> data/map/fresh.json

Each takes --work W --gefs-dir G --far F --ecmwf E; E holds ifs_near_YYYY.npz and air_near_YYYY.npz (scripts/data/ecmwf_near.py).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "data")]
import days  # noqa: E402
import second  # noqa: E402
from ecmwf_near import AIR_STEPS  # noqa: E402
from ecmwf_near import air as ecmwf_air  # noqa: E402
from fine import LOWEST_M, MODEL  # noqa: E402
from run import CHUNK, DATA, WINTERS, everyone  # noqa: E402
from score import NEW_KM, seen_at  # noqa: E402

from maloti import ai_weather, blind, ecmwf_rival, everywhere, fine, looks, mountain, round7, round8, snowfall3  # noqa: E402
from maloti.providers import ai_weather as ai_weather_files  # noqa: E402
from maloti.providers import gefs, upper  # noqa: E402

KEY = ["site_id", "date"]
TAUGHT = (2016, 2017, 2018, 2019, 2021, 2022, 2024)
AIR_OF = {2: (42, 54), 3: (66, 78)}  # hours of the air read for each lead
PLAIN = [f"ec_{c}" for c in ecmwf_rival.PLAIN]
OPINIONS = {"now": round8.EYES, "ecmwf": [*round8.EYES, *PLAIN], "air": [*round8.EYES, *PLAIN, *snowfall3.AIR]}
RIVALS = {"noaa": days.COLUMNS["noaa"], "satellite": days.COLUMNS["satellite"], "ecmwf_terrain": [*PLAIN, "elevation_m", "slope_deg", "aspect_sin", "aspect_cos", "season_sin", "season_cos"]}


def orography(name: str) -> np.ndarray:
    return pd.read_csv(DATA / "practice" / f"{name}_orography.csv", index_col=0).to_numpy()


def ecmwf(folder: Path, winter: int, places: pd.DataFrame, lead: int) -> pd.DataFrame:
    """ECMWF's forecast at the height of each place and the air above it, `lead` days ahead. Days whose run is missing are left out."""
    return ecmwf_of(ai_weather.load(folder / f"ifs_near_{winter}.npz", test_winters=True), upper.load(folder / f"air_near_{winter}.npz", winter), upper.runs_of(winter), places, lead)


def ecmwf_of(forecast: dict, above: np.ndarray, runs: pd.DatetimeIndex, places: pd.DataFrame, lead: int) -> pd.DataFrame:
    e = ecmwf_rival.features(forecast, orography("gfs"), places, lead)
    e = e[[*KEY, *ecmwf_rival.PLAIN]].rename(columns=dict(zip(ecmwf_rival.PLAIN, PLAIN, strict=True)))
    a = snowfall3.air(above[:, :, :, [AIR_STEPS.index(h) for h in AIR_OF[lead]]], runs, places, orography("gefs")).dropna()
    return e.merge(a.assign(date=a.date + pd.Timedelta(days=lead - 1)), on=KEY, validate="1:1").astype({c: "float32" for c in (*PLAIN, *snowfall3.AIR)})


def joined(now: np.ndarray, other: np.ndarray, choice: str) -> np.ndarray:
    """The circle's chance: the other opinion alone, or the average of both odds."""
    return snowfall3.odds_mean([now, other]) if choice.startswith("now+") else other


def with_ecmwf(t, lead: int, later: dict, sites, read, noaa: Path, grounds: dict, far: Path):
    """For the daily map: a function that gives the circles' chances at some places for the day `lead` days after the newest run. `later` is what
    `ecmwf_run` gave for every run, in order, under its day."""
    (columns, model), choice = fine.load(MODEL, f"fresh_{lead}")[0]["ecmwf"], chosen()
    runs = pd.DatetimeIndex(sorted(later))
    f = {"runs": runs, **{k: np.stack([later[r][k] for r in runs]).astype(float)[:, None] for k in ("precip", "temp")}}
    f["precip"] = np.clip(f["precip"], 0, None)
    above, day = upper.unpack(np.stack([later[r]["air"] for r in runs])), runs[-1] + pd.Timedelta(days=lead)

    def circles(places: pd.DataFrame) -> pd.DataFrame:
        at = everywhere.inputs(t, places, sites, read, noaa, grounds, lead, far, True)
        at = at[at.date == day]
        at = at.merge(ecmwf_of(f, above, runs, places, lead), on=KEY, validate="1:1")
        if len(at) != len(places):
            raise ValueError("ECMWF's forecast does not cover every place")
        now = np.mean([m.predict_proba(at[t.cover["maloti"][0]])[:, 1] for m in t.cover["maloti"][1]], axis=0)
        return at[KEY].assign(maloti=joined(now, model.predict_proba(at[columns])[:, 1], choice))
    return circles


def ecmwf_run(run: pd.Timestamp) -> dict[str, np.ndarray]:
    """One run of ECMWF's main forecast, as `with_ecmwf` takes it. Only for runs since 2024."""
    got = ai_weather_files._ecmwf_job(("ifs", run, 0, (*gefs.STEPS, *gefs.FAR_STEPS)))
    return {"precip": got["precip"].astype("float32"), "temp": got["temp"].astype("float32"), "air": ecmwf_air(run)}


def table(a, proto) -> None:
    p, sites = days.plan(proto, a.lead), pd.read_csv(DATA / "practice" / "sites.csv")
    wx = pd.concat([mountain.season_features(near, sites, orography("gefs"), a.lead, far) for near, far in (days.noaa_of(a, w) for w in TAUGHT)], ignore_index=True)
    data = days.Data("", p, max(TAUGHT), max(TAUGHT), wx)
    t, _ = data.table(None, sorted({*round8.EYES, *RIVALS["noaa"], *round8.SATELLITE}))
    e = pd.concat([ecmwf(a.ecmwf, w, sites, a.lead) for w in TAUGHT], ignore_index=True)
    t = t.merge(e, on=KEY, validate="1:1")
    t.to_pickle(a.work / f"fresh_table{a.lead}.pkl")
    print("table", a.lead, len(t), "rows,", int(t.y.notna().sum()), "known", flush=True)


def _left_out(job) -> pd.DataFrame:
    path, lead, winter = job
    t, p = pd.read_pickle(path), days.plan(days.t_proto(), lead)
    t = t[t.y.notna()]
    learn, at = t[t.winter != winter], t[t.winter == winter]
    others = RIVALS if lead == 2 else {"satellite": RIVALS["satellite"]}  # the choice needs only the satellites
    return at[[*KEY, "winter", "y"]].assign(**{n: round7.build(n, p).fit(learn[c], learn.y.astype(int)).predict_proba(at[c])[:, 1] for n, c in {**OPINIONS, **others}.items()})


def building(a, proto) -> None:
    """2016 to 2024, each winter scored by models that did not learn from it. `bare`: the satellites alone give snow less than 50%."""
    with ProcessPoolExecutor(4) as ex:
        q = pd.concat(ex.map(_left_out, [(a.work / f"fresh_table{a.lead}.pkl", a.lead, w) for w in TAUGHT]), ignore_index=True)
    for n in ("ecmwf", "air"):
        q[f"now+{n}"] = snowfall3.odds_mean([q.now, q[n]])
    q.to_pickle(a.work / f"fresh_building{a.lead}.pkl")
    rec = {}
    for cut, d in (("all", q), ("bare", q[q.satellite < 0.5])):
        e = pd.DataFrame({n: (d[n] - d.y) ** 2 for n in q.columns[4:]})
        by = e.groupby(d.winter).sum()
        rec[cut] = {n: {"removed": float(1 - e[n].sum() / e.now.sum()), "winters_better": int((by[n] < by.now).sum())} for n in e}
        print(a.lead, cut, len(d), int(d.y.sum()), json.dumps(rec[cut]), flush=True)
    (DATA / "map" / f"fresh_building_{a.lead}.json").write_text(json.dumps(rec, indent=1) + "\n")


def chosen() -> str:
    return json.loads((DATA / "map" / "fresh_choice.json").read_text())["chosen"]


def teach(a, proto) -> None:
    p, t = days.plan(proto, a.lead), pd.read_pickle(a.work / f"fresh_table{a.lead}.pkl")
    t, n = t[t.y.notna()], chosen().removeprefix("now+")
    fit = lambda c: (c, round7.build("", p).fit(t[c], t.y.astype(int)))  # noqa: E731
    days.store({"ecmwf": fit(OPINIONS[n]), "ecmwf_terrain": fit(RIVALS["ecmwf_terrain"])}, f"fresh_{a.lead}", {"winters": list(TAUGHT), "mornings": len(t)})
    print("taught", a.lead, len(t), flush=True)


_held: dict = {}


def _load(a, winter: int) -> None:
    days._load(a, winter)
    _held.update(a=a, winter=winter, fresh=fine.load(MODEL, f"fresh_{a.lead}")[0])


def _chunk(k: int) -> pd.DataFrame:
    h, a = days._held, _held["a"]
    p = h["sites"] if k < 0 else h["places"].iloc[k * CHUNK:(k + 1) * CHUNK]
    at = everywhere.inputs(h["t"], p, h["sites"], h["read"], h["near"], h["grounds"], a.lead, h["far"])
    at = at.merge(ecmwf(a.ecmwf, _held["winter"], p, a.lead), on=KEY, validate="1:1")
    if "elevation_m" not in at:
        at = at.merge(p[["site_id", "elevation_m"]], on="site_id")
    return at[KEY].assign(**{n: m.predict_proba(at[c])[:, 1].astype("float32") for n, (c, m) in _held["fresh"].items()})


def chances(a, proto) -> None:
    n = -(-len(everyone()[1]) // CHUNK)
    for w in WINTERS:
        with ProcessPoolExecutor(os.cpu_count(), initializer=_load, initargs=(a, w)) as ex:
            got = pd.concat(ex.map(_chunk, range(-1, n)), ignore_index=True)
        now = pd.read_pickle(a.work / f"chances{a.lead}_{w}.pkl")
        q = now.rename(columns={"maloti": "now"}).merge(got, on=KEY, how="left", validate="1:1")
        gone = q.ecmwf.isna()  # no run from ECMWF: the map as it is now
        q["maloti"] = np.where(gone, q.now, joined(q.now.to_numpy(), q.ecmwf.fillna(0.5).to_numpy(), chosen())).astype("float32")
        q.to_pickle(a.work / f"fresh{a.lead}_{w}.pkl")
        print("chances", a.lead, w, len(q), "rows,", int(gone.sum()), "without ECMWF", flush=True)


def score(a, proto) -> None:
    u, places = proto["uncertainty"], everyone()[1]
    truth, rec = seen_at(places, a.work / "s2_box.npz"), {"schema": "maloti.snow-map-fresh/1", "chosen": chosen(), "leads": {}}
    rivals = ["now", "noaa", "satellite", "ecmwf_terrain"]
    for lead in days.LEADS:
        a.lead = lead
        q = pd.concat([pd.read_pickle(a.work / f"fresh{lead}_{w}.pkl") for w in WINTERS], ignore_index=True).dropna(subset=["ecmwf_terrain"])
        p = q.merge(truth, on=KEY, validate="1:1").rename(columns={"maloti": blind.MODEL}).assign(winter=lambda f: f.date.dt.year)
        p = p.merge(places[["site_id", "elevation_m", "site_km"]], on="site_id")
        p = p[(p.site_km >= NEW_KM) & (p.elevation_m >= LOWEST_M)]
        p.to_pickle(a.work / f"fresh_judged{lead}.pkl")
        every, bare = blind.judge(p, rivals, u), blind.judge(p[p.satellite < 0.5], ["now", "noaa", "ecmwf_terrain"], u)
        new, old = [], []
        pair, about = fine.load(MODEL, f"squares_{lead}")
        for w in WINTERS:
            d = days.table(a, w)
            at = pd.read_pickle(a.work / f"fresh{lead}_{w}.pkl")
            ground, cells = fine.Ground.load(), None
            share = looks.share(*pair, d["x"])
            by = {x: g.set_index("site_id").maloti.reindex(places.site_id).to_numpy() for x, g in at.groupby("date")}
            cells = d["cell"]
            c = np.empty(len(share), "float32")
            for x in np.unique(d["day"]):
                k = d["day"] == x
                c[k] = ground.spread(by[pd.Timestamp(x)])[cells[k]]
            for chance, into in ((c, new), (d["chance"], old)):
                e = chance * share
                into.append(pd.DataFrame({"date": d["day"], "e": (e - d["y"]) ** 2, "said": e, "called": e >= 0.5, "hit": (e >= 0.5) & d["y"], "white": d["y"], "n": 1})
                            .groupby("date").sum().astype(float))
        new, old = pd.concat(new), pd.concat(old)
        week = new.index.year * 100 + new.index.day_of_year // 7
        b = np.column_stack([new.e.groupby(week).sum(), old.e.groupby(week).sum()])
        s = b[np.random.default_rng(u["seed"]).integers(len(b), size=(u["bootstrap_draws"], len(b)))].sum(1)
        facts = lambda t: {"right": t.hit.sum() / t.called.sum(), "found": t.hit.sum() / t.white.sum(), "said_over_seen": t.said.sum() / t.white.sum()}  # noqa: E731
        big = new.white * second.KM2 >= second.LARGE_KM2
        sq = {"removed": 1 - b[:, 0].sum() / b[:, 1].sum(), "range": np.quantile(1 - s[:, 0] / s[:, 1], [0.025, 0.975]).tolist(), "new": facts(new), "now": facts(old),
              "large": [{"date": f"{x:%Y-%m-%d}", "seen_km2": new.white[x] * second.KM2, "new": new.said[x] * second.KM2, "now": old.said[x] * second.KM2} for x in new.index[big]]}
        m = blind.MODEL
        rules = {"fresh_less_error": bool(bare["over"]["now"]["removed_95pct"][0] > 0),
                 "fresh_finds_more": bool(bare["calls"][m]["caught"] >= bare["calls"]["now"]["caught"] and bare["calls"][m]["right"] >= 0.7),
                 "all_less_error": bool(every["over"]["now"]["removed"] > 0), "level": bool(0.8 <= every["said"][m] / every["seen"] <= 1.25),
                 "squares_less_error": bool(sq["removed"] > 0), "squares_level": bool(0.8 <= sq["new"]["said_over_seen"] <= 1.25)}
        rec["leads"][str(lead)] = {"places": every, "fresh": bare, "squares": sq, "rules": rules, "passed": all(rules.values())}
        for name, j in (("all", every), ("fresh", bare)):
            print(lead, name, j["mornings"], j["snowy"], "said/seen", round(j["said"][m] / j["seen"], 2),
                  {k: (round(v["right"], 3), round(v["caught"], 3)) for k, v in j["calls"].items() if v["called"]},
                  {k: (round(v["removed"], 3), [round(x, 3) for x in v["removed_95pct"]]) for k, v in j["over"].items()})
        print(lead, "squares", json.dumps(sq, default=float), "\n", rules, flush=True)
    (DATA / "map" / "fresh.json").write_text(json.dumps(rec, indent=1, default=float) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    steps = {"table": table, "building": building, "teach": teach, "chances": chances, "score": score}
    ap.add_argument("step", choices=list(steps))
    ap.add_argument("--lead", type=int, choices=days.LEADS)
    for n in ("work", "gefs-dir", "far", "ecmwf"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    a = ap.parse_args(argv)
    np.random.seed(0)
    steps[a.step](a, days.t_proto())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
