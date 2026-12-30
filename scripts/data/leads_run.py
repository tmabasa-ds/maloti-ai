"""Snow on the ground one to five days ahead, as docs/LEAD_TIMES_DESIGN.md says.

    python scripts/data/leads_run.py lead --lead 3 --forecasts F --work W    # teach on the winters before 2020, chances for 2021 to 2026
    python scripts/data/leads_run.py score --work W                          # once all five are there

F holds gefs_YYYY.npz and gefs_far_YYYY.npz (gefs_season.py, the second with --far) and ifs_YYYY.npz (leads_ecmwf.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import blind, ecmwf_rival, leads, mountain, round3, round4, round5
from maloti.protocol import load_protocol

ROOT = Path(__file__).resolve().parents[2]
DATA, HELD, RESULT = ROOT / "data" / "practice", ROOT / "data" / "blind", ROOT / "data" / "practice" / "leads.json"
WINTERS = tuple(y for y in range(2000, 2027) if y != 2020)
IFS = (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025, 2026)
FIRST_DAY = (5, 5)  # the first morning that a five-day outlook covers; the same mornings are used at every lead
OLD = {"labels_terra": ("labels", "labels_terra_2020"), "labels_aqua": ("labels_aqua", "labels_aqua_2020"), "raw_terra": ("raw_terra", "raw_terra_2020"),
       "raw_aqua": ("raw_aqua", "raw_aqua_2020")}


def modis() -> dict[str, pd.DataFrame]:
    return {k: pd.concat([*(pd.read_csv(DATA / f"{n}.csv.gz") for n in names), pd.read_csv(HELD / f"{k}.csv.gz")], ignore_index=True) for k, names in OLD.items()}


def sentinel() -> pd.DataFrame:
    s = pd.concat([pd.read_csv(DATA / "sentinel2.csv.gz"), pd.read_csv(HELD / "sentinel2.csv.gz")], ignore_index=True)
    return s[s.date.str[:4].astype(int).isin(leads.SCORED)].reset_index(drop=True)


def reader(proto, m: dict) -> pd.DataFrame:
    """Every winter read by a snow reader that did not see it and that learned from Sentinel-2 up to 2020 only."""
    teach = pd.concat([pd.read_csv(DATA / f"{n}.csv.gz") for n in ("sentinel2", "sentinel2_teaching")], ignore_index=True)
    teach = teach[teach.date.str[:4].astype(int) <= leads.LAST_TAUGHT]
    return round5.Readers(round4.measured(*(m[k] for k in OLD), 9999), teach, proto).read(None)


def ground(name: str) -> np.ndarray:
    return pd.read_csv(DATA / f"{name}_orography.csv", index_col=0).to_numpy()


def after_first(d: pd.DataFrame) -> pd.DataFrame:
    return d[(d.date.dt.month * 100 + d.date.dt.day) >= FIRST_DAY[0] * 100 + FIRST_DAY[1]].reset_index(drop=True)


def lead(a, proto) -> None:
    sites, m, plan = pd.read_csv(DATA / "sites.csv"), modis(), leads.plan(proto, a.lead)
    weather = pd.concat([mountain.season_features(a.forecasts / f"gefs_{w}.npz", sites, ground("gefs"), a.lead, a.forecasts / f"gefs_far_{w}.npz") for w in WINTERS], ignore_index=True)
    read = reader(plan, m)
    m = {k: v[v.date.str[:4].astype(int).isin(WINTERS)].reset_index(drop=True) for k, v in m.items()}
    d = after_first(leads.table(sites, m, weather, read, plan))
    print("lead", a.lead, len(d), "mornings,", int(d.y.notna().sum()), "clear", flush=True)
    p = leads.chances(d, plan)
    ifs = pd.concat([ecmwf_rival.features(aw.load(a.forecasts / f"ifs_{w}.npz", test_winters=True), ground("gfs"), sites, a.lead) for w in IFS], ignore_index=True)
    ifs = ifs.merge(d[leads.KEY], on=leads.KEY, validate="1:1").drop(columns="winter").assign(winter=lambda f: f.date.dt.year)
    p = p.merge(leads.ecmwf_chances(ifs, d, plan), on=leads.KEY, how="left", validate="1:1")
    p = p.merge(leads.bare_before(read, sites, plan["persistence"]["max_age_days"]), on=leads.KEY, how="left", validate="1:1")
    a.work.mkdir(parents=True, exist_ok=True)
    p.to_csv(a.work / f"leads_{a.lead}.csv.gz", index=False, float_format="%.5f", compression={"method": "gzip", "mtime": 0})
    print(p.drop(columns=["site_id", "date"]).mean().round(4).to_dict())


def score(a, proto) -> None:
    u, by = proto["uncertainty"], {n: pd.read_csv(a.work / f"leads_{n}.csv.gz", parse_dates=["date"]) for n in leads.LEADS}
    names = [*leads.FITTED, leads.ECMWF]
    same = None
    for p in by.values():
        k = pd.MultiIndex.from_frame(p.dropna(subset=names)[leads.KEY])
        same = k if same is None else same.intersection(k)
    by = {n: p[pd.MultiIndex.from_frame(p[leads.KEY]).isin(same)].sort_values(leads.KEY, ignore_index=True) for n, p in by.items()}
    seen = sentinel()
    rec: dict = {"schema": "maloti.leads/1", "winters": list(leads.SCORED), "taught_to": leads.LAST_TAUGHT, "leads": {}}
    for kind in ("all", "new_snow"):
        out = {}
        for n, p in by.items():
            p = p if kind == "all" else p[p.bare]
            own = p[p.y.notna()].astype({"y": int})
            out[n] = {"own_record": leads.judge(own, u), "sentinel2": leads.judge(round3.referee(p, seen), u)}
            out[n]["can_call"] = leads.can_call(out[n]["own_record"], out[n]["sentinel2"])
        rec["leads"][kind] = {"horizon": leads.horizon({n: v["can_call"] for n, v in out.items()}), "by_lead": out}
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for kind, r in rec["leads"].items():
        for k in ("sentinel2", "own_record"):
            print(f"\n{kind}, {k}")
            for n, v in r["by_lead"].items():
                j = v[k]
                c = j["calls"][blind.MODEL]
                print(f"  {n} days: {j['mornings']} mornings, {j['snowy']} snowy on {j['snowy_days']} days, seen {j['seen']:.3f} said {j['said'][blind.MODEL]:.3f},",
                      f"error {j['error'][blind.MODEL]:.4f}, right {c['right']:.0%} caught {c['caught']:.0%} |",
                      ", ".join(f"{x} {g['removed']:+.0%} [{g['removed_95pct'][0]:+.0%}, {g['removed_95pct'][1]:+.0%}]" for x, g in j["over"].items()), "|", v["can_call"])
        print("HORIZON", kind, r["horizon"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["lead", "score"])
    ap.add_argument("--lead", type=int, choices=leads.LEADS)
    ap.add_argument("--forecasts", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=RESULT)
    a = ap.parse_args(argv)
    np.random.seed(0)
    {"lead": lead, "score": score}[a.step](a, load_protocol(ROOT / "protocol" / "protocol.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
