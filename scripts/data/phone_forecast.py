"""The plain forecast a phone shows, scored on Maloti snow, as docs/PHONE_FORECAST_DESIGN.md says.

    python scripts/data/snowfall3_run.py check --again --work W
    python scripts/data/phone_forecast.py --work W --forecasts DIR --gefs DIR2    # ifs_YEAR.npz and gefs_YEAR.npz of 2021 to 2024
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import ai_weather as aw
from maloti import mountain, snowfall

ROOT = Path(__file__).resolve().parents[2]
DATA, HELD, OUT = ROOT / "data" / "practice", ROOT / "data" / "blind", ROOT / "data" / "practice" / "phone_forecast.json"
CUTS, MAIN = (0.25, 1.0, 2.5), 1.0
GROUND = {"ifs": "gfs", "gefs": "gefs", "fgn": "gfs"}
NAMES = {"ifs": "ecmwf", "gefs": "noaa", "fgn": "google"}


def snow(files: dict[str, list[Path]], sites: pd.DataFrame) -> pd.DataFrame:
    """Snow (mm of water) per site and day, at the model's own ground and at the real height."""
    out = None
    for kind, paths in files.items():
        g = pd.read_csv(DATA / f"{GROUND[kind]}_orography.csv", index_col=0).to_numpy()
        low = sites.assign(elevation_m=np.einsum("sij,ij->s", mountain.bilinear(sites), g))
        for how, where in (("plain", low), ("real_height", sites)):
            t = pd.concat([aw.to_sites(aw.load(f, test_winters=True), g, where)[[*snowfall.KEY, "snow_mm"]] for f in paths], ignore_index=True)
            t = t.rename(columns={"snow_mm": f"{NAMES[kind]}_{how}"})
            out = t if out is None else out.merge(t, on=snowfall.KEY, validate="1:1")
    return out.dropna()


def counts(said: np.ndarray, fell: np.ndarray) -> dict:
    hit, n = int((said & fell).sum()), int(said.sum())
    return {"found": hit, "missed": int(fell.sum()) - hit, "false_alarms": n - hit, "found_share": hit / int(fell.sum()), "right_share": hit / n if n else None}


def gap(a: np.ndarray, b: np.ndarray, fell: np.ndarray, week: np.ndarray, draws: int = 2000) -> list[float]:
    """95% range of (share found by a) - (share found by b), whole weeks redrawn."""
    w, at = np.unique(week, return_inverse=True)
    d, n = np.bincount(at, (a & fell).astype(float) - (b & fell), len(w)), np.bincount(at, fell, len(w))
    pick = np.random.default_rng(0).integers(0, len(w), (draws, len(w)))
    return np.nanpercentile(d[pick].sum(1) / np.maximum(n[pick].sum(1), 1), [2.5, 97.5]).tolist()


def fewer(a: np.ndarray, b: np.ndarray, week: np.ndarray, draws: int = 2000) -> list[float]:
    """95% range of the share of b's false alarms that a does not make, whole weeks redrawn."""
    w, at = np.unique(week, return_inverse=True)
    pick = np.random.default_rng(0).integers(0, len(w), (draws, len(w)))
    return np.percentile(1 - np.bincount(at, a, len(w))[pick].sum(1) / np.maximum(np.bincount(at, b, len(w))[pick].sum(1), 1), [2.5, 97.5]).tolist()


def score(w: pd.DataFrame, d: pd.DataFrame, ours: str | None) -> dict:
    t, row, which = snowfall.days_of(w.assign(days=(w.closed - w.opened).dt.days), d)
    fell, week = t.fell.to_numpy().astype(bool), (t.winter * 100 + t.closed.dt.day_of_year // 7).to_numpy()
    rec: dict = {"windows": len(t), "snowfalls": int(fell.sum()), "days": int(t[fell].closed.nunique()), "forecast": {}}
    most = {c: np.maximum.reduceat(d[c].to_numpy()[row], np.flatnonzero(np.r_[True, np.diff(which) > 0])) for c in d if c not in snowfall.KEY}
    for c, mm in most.items():
        rec["forecast"][c] = {str(k): counts(mm >= k, fell) for k in CUTS}
    if ours:
        p = t[ours].to_numpy()
        rec["ours_at_50"] = counts(p >= 0.5, fell)
        for c, mm in most.items():
            said = mm >= MAIN
            cut = np.sort(p[~fell])[::-1][(said & ~fell).sum()]
            rec["forecast"][c]["ours_minus_it_at_50"] = gap(p >= 0.5, said, fell, week)
            rec["forecast"][c]["ours_same_false_alarms"] = {**counts(p > cut, fell), "minus_it": gap(p > cut, said, fell, week)}
            same = p >= np.sort(p[fell])[::-1][(said & fell).sum() - 1]  # asked after the first scores: ours loosened until it finds as many
            rec["forecast"][c]["ours_same_found"] = {**counts(same, fell), "fewer_false_alarms": 1 - (same & ~fell).sum() / (said & ~fell).sum(), "range": fewer(same & ~fell, said & ~fell, week)}
            years = {str(y): (t.winter == y).to_numpy() for y in sorted(t.winter.unique())}
            rec["forecast"][c]["by_winter"] = {y: {"it": counts(said[g], fell[g]), "ours_at_50": counts(p[g] >= 0.5, fell[g])} for y, g in years.items()}
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--forecasts", type=Path, required=True)
    ap.add_argument("--gefs", type=Path, required=True)
    ap.add_argument("--ours", type=Path, help="version 3's chances for 2022 to 2024, each winter held out (snowfall3_run.py building)")
    a = ap.parse_args()
    sites = pd.read_csv(DATA / "sites.csv")
    now = snow({k: [HELD / f"{k}_{y}.npz" for y in (2025, 2026)] for k in ("ifs", "gefs")}, sites)
    kept = pd.read_pickle(a.work / "check_windows.pkl")
    rec = {"schema": "maloti.phone-forecast/1", "cut_mm": MAIN, "2025_2026": {k: score(kept[k], now, "version3") for k in ("sentinel2", "own_record")}}
    years = (2021, 2022, 2023, 2024)
    before = snow({"ifs": [a.forecasts / f"ifs_{y}.npz" for y in years], "gefs": [a.gefs / f"gefs_{y}.npz" for y in years]}, sites)
    w = snowfall.windows(snowfall.looks_sentinel(pd.read_csv(DATA / "sentinel2.csv.gz")), snowfall.SENTINEL_MAX_DAYS)
    rec["2021_2024"] = {"sentinel2": score(w[w.winter.isin(years)].reset_index(drop=True), before, None)}
    if a.ours:  # Google's model, 2022 to 2024, beside ours from models that did not learn from the winter scored
        years = (2022, 2023, 2024)
        late = snow({"fgn": [a.forecasts / f"fgn_{y}.npz" for y in years], "ifs": [a.forecasts / f"ifs_{y}.npz" for y in years], "gefs": [a.gefs / f"gefs_{y}.npz" for y in years]}, sites)
        rec["2022_2024"] = {k: score(w.drop(columns="days", errors="ignore"), late, "version3") for k, w in pd.read_pickle(a.ours).items()}
    # mornings with snow lying: did the forecast for that day mention snow at all?
    s = snowfall.looks_sentinel(pd.read_csv(HELD / "sentinel2.csv.gz")).merge(now, on=snowfall.KEY)
    lying = s[s.snow]
    rec["snow_lying_2025_2026"] = {"mornings": len(lying), "forecast_says_snow_that_day": {c: float((lying[c] >= MAIN).mean()) for c in now if c not in snowfall.KEY}}
    OUT.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for era, js in [x for x in rec.items() if x[0][:2] == "20"]:
        for j, r in js.items():
            print(f"\n{era} {j}: {r['windows']} windows, {r['snowfalls']} snowfalls, {r['days']} days; ours", r.get("ours_at_50"))
            for c, v in r["forecast"].items():
                print(" ", c, {k: (round(x["found_share"], 2), round(x["right_share"], 2), x["false_alarms"]) for k, x in v.items() if k in map(str, CUTS)})
                if "by_winter" in v:
                    print("     gap at 50%", np.round(v["ours_minus_it_at_50"], 2), "same alarms", v["ours_same_false_alarms"])
                    print("    ", {y: [(round(q["found_share"], 2), round(q["right_share"], 2)) for q in z.values()] for y, z in v["by_winter"].items()})
    print(rec["snow_lying_2025_2026"])


if __name__ == "__main__":
    main()
