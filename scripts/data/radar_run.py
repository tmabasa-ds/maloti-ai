"""The radar test, as docs/RADAR_1_DESIGN.md says.

    python scripts/data/radar_run.py --boxes /path/to/boxes --gefs-dir /path/to/gefs --every /path/to/every.pkl --work /tmp/radar
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from sklearn.ensemble import HistGradientBoostingClassifier

from maloti import radar, review, round3, round4, round7
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import DATA, ROOT, features  # noqa: E402

YEARS, SCORED = (2018, 2019, 2020, 2021, 2022, 2023, 2024), (2018, 2019, 2021, 2022, 2023, 2024)
KEY = ["site_id", "date"]


def held_out(train: pd.DataFrame, rows: pd.DataFrame, columns: list[str], target: str, trees: dict) -> np.ndarray:
    """Chances for `rows`, each winter from a model taught on `train` without that winter."""
    out = np.full(len(rows), np.nan)
    for w in np.unique(rows.winter):
        t, at = train[train.winter != w], (rows.winter == w).to_numpy()
        out[at] = HistGradientBoostingClassifier(**trees, early_stopping=False).fit(t[columns], t[target].astype(int)).predict_proba(rows.loc[at, columns])[:, 1]
    return out


def caught(d: pd.DataFrame, score: str) -> dict:
    bare, snow = d[score][d.y == 0].to_numpy(), d[score][d.y == 1].to_numpy()
    cut = radar.cutoff(bare)
    rank = (pd.concat([d[score][d.y == 1], d[score][d.y == 0]]).rank().to_numpy()[: len(snow)].sum() - len(snow) * (len(snow) + 1) / 2) / (len(snow) * len(bare))
    found = {"cut": cut, "caught": float((snow > cut).mean()), "false": float((bare > cut).mean()), "auc": float(rank)}
    return {"snowy": len(snow), "snowy_days": int(d.date[d.y == 1].nunique()), "bare": len(bare), **found}


def caught_range(d: pd.DataFrame, score: str, draws: int, seed: int) -> list[float]:
    """Winters, then days within winters, drawn again; the cut-off is set afresh each time."""
    rng, by = np.random.default_rng(seed), [[g for _, g in w[["date", "y", score]].groupby("date")] for _, w in d.groupby("winter")]
    by = [[(g[score][g.y == 0].to_numpy(), g[score][g.y == 1].to_numpy()) for g in w] for w in by]
    out = []
    for _ in range(draws):
        pick = [by[i][j] for i in rng.integers(len(by), size=len(by)) for j in rng.integers(len(by[i]), size=len(by[i]))]
        bare, snow = (np.concatenate([p[k] for p in pick]) for k in (0, 1))
        if len(snow):
            out.append((snow > radar.cutoff(bare)).mean())
    return [float(v) for v in np.quantile(out, [0.025, 0.975])]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("boxes", "gefs-dir", "every", "work"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    a = ap.parse_args(argv)
    a.work.mkdir(parents=True, exist_ok=True)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    trees, u = proto["models"]["boosting"], proto["uncertainty"]
    sites = pd.read_csv(DATA / "sites.csv")
    rec: dict = {"schema": "maloti.radar1/1"}

    f = radar.changes(*radar.load(a.boxes, sites, YEARS))
    read = pd.read_csv(DATA / "snow_reading.csv.gz", parse_dates=["date"])
    read = read[read.date.dt.year.isin(SCORED)].assign(y=lambda r: (r.snow >= 0.5).astype(float).where(r.snow.notna()))
    side = radar.either_side(read)
    side["winter"] = side.date.dt.year
    p = f[f.date.dt.year.isin(SCORED)].merge(side, on=KEY, validate="1:1").merge(sites[["site_id", "elevation_m"]], on="site_id")

    # How often radar can help at all
    hidden = side[side.today.isna() & (side.after == 1)].merge(f[KEY].assign(radar=True), on=KEY, how="left")
    rec["overlap"] = {str(w): {"hidden_snowy": len(g), "with_radar": int(g.radar.notna().sum()), "passes_per_site": round(len(p[p.winter == w]) / len(sites), 1)} for w, g in hidden.groupby("winter")}

    # Gate 1
    sure = p[(p.before == p.after) & (p.today.isna() | (p.today == p.after))].assign(y=lambda d: d.after).reset_index(drop=True)
    sure["radar"] = held_out(sure, sure, radar.RADAR, "y", trees)
    sure["height"] = held_out(sure, sure, ["elevation_m"], "y", trees)
    sure["fixed"] = -sure.vv_mean
    cloud, clear = sure[sure.today.isna()], sure[sure.today.notna()]
    rec["gate1"] = {"under_cloud": {s: caught(cloud, s) for s in ("radar", "both_drop2", "fixed", "height")}, "clear": {s: caught(clear, s) for s in ("radar", "both_drop2", "fixed", "height")},
                    "range": caught_range(cloud, "radar", 1000, u["seed"]), "by_winter": {str(w): caught(g, "radar") for w, g in cloud.groupby("winter") if g.y.sum() >= 10}}
    p["radar"] = held_out(sure, p, radar.RADAR, "y", trees)
    cut = rec["gate1"]["under_cloud"]["radar"]["cut"]
    came = p[p.today.isna() & (p.before == 0) & (p.after == 1)]
    rec["gate1"]["arrived"] = {"n": len(came), "caught": float((came.radar > cut).mean())}
    rec["gate1"]["pass"] = rec["gate1"]["under_cloud"]["radar"]["caught"] >= 0.5
    sure.to_pickle(a.work / "gate1.pkl")
    print(json.dumps({k: rec[k] for k in ("overlap", "gate1")}, indent=1), flush=True)

    # The latest pass at every site-day, up to 3 days old for the map
    def latest(max_age: int, lag: int) -> pd.DataFrame:
        parts = []
        for k in range(max_age, lag - 1, -1):
            parts.append(p[[*KEY, "radar", *radar.RADAR]].assign(date=p.date + pd.Timedelta(days=k), radar_age=float(k)))
        return pd.concat(parts, ignore_index=True).drop_duplicates(KEY, keep="last")

    # Gate 2
    weather = features(a.gefs_dir, sites)
    weather = weather[weather.date.dt.year.isin(SCORED)]
    days = round7.past_days(weather)
    today = [c for c in weather if c.startswith("site_") and c != "site_id"]
    look = round4.looks(read, sites, 0, 7).merge(round7.alike(read, sites, 0, 7), on=KEY)
    d = side[side.today.isna() & side.tomorrow.notna()].assign(y=lambda x: x.tomorrow).merge(look, on=KEY).merge(weather[[*KEY, *today]], on=KEY).merge(days[[*KEY, *round7.SITE_DAYS]], on=KEY)
    d = d.merge(sites.drop(columns=["latitude", "longitude", "core"]), on="site_id")
    turn = 2 * np.pi * d.date.dt.dayofyear / 365.25
    d = d.assign(season_sin=np.sin(turn), season_cos=np.cos(turn)).merge(latest(3, 0), on=KEY, how="left").reset_index(drop=True)
    base = [*round4.READ, *round4.NEAR_READ, *round7.ALIKE, *today, *round7.SITE_DAYS, "elevation_m", "slope_deg", "aspect_sin", "aspect_cos", "relief_m", "season_sin", "season_cos"]
    d["without"] = held_out(d, d, base, "y", trees)
    d["with"] = held_out(d, d, [*base, "radar", "radar_age", *radar.RADAR], "y", trees)
    d.to_pickle(a.work / "gate2.pkl")
    cases = {"pass_that_day": d[d.radar_age == 0], "pass_within_3_days": d[d.radar_age.notna()], "every_hidden_day": d}
    rec["gate2"] = {k: {**review.compare(g, "with", "without", u["bootstrap_draws"], u["seed"]), "mornings": len(g), "snowy": int(g.y.sum())} for k, g in cases.items()}
    rec["gate2"]["by_winter"] = {str(w): float(1 - ((g["with"] - g.y) ** 2).sum() / ((g["without"] - g.y) ** 2).sum()) for w, g in cases["pass_that_day"].groupby("winter")}
    # Added after the result was seen: what a radar that was never wrong could do, on the days it passed. It decides nothing.
    wrong = (d["without"] - d.y) ** 2
    eras = {"two_satellites_2018_2019": d.winter <= 2019, "one_satellite_2022_2024": d.winter >= 2022}
    rec["gate2"]["afterthought_perfect_radar"] = {n: float(wrong[g & (d.radar_age == 0)].sum() / wrong[g].sum()) for n, g in eras.items()}
    rec["gate2"]["pass"] = rec["gate2"]["pass_that_day"]["skill_95pct"][0] > 0
    print(json.dumps(rec["gate2"], indent=1), flush=True)

    # Gate 3
    e = pd.read_pickle(a.every)
    e = e[e.winter.isin(SCORED)][[*KEY, "winter", "elevation_m", "y", "alike"]].reset_index(drop=True)
    e = e.merge(round4.looks(read, sites, 2, 7), on=KEY, how="left").merge(latest(6, 2), on=KEY, how="left")
    e["logit"] = logit(e["alike"].clip(1e-5, 1 - 1e-5))
    own = e[e.y.notna()]
    small = ["logit", "read_age", "read_snow"]
    e["without"], e["with"] = held_out(own, e, small, "y", trees), held_out(own, e, [*small, "radar", "radar_age", *radar.RADAR], "y", trees)
    e.to_pickle(a.work / "gate3.pkl")
    seen = round3.referee(e, pd.read_csv(DATA / "sentinel2.csv.gz"))
    rec["gate3"] = {}
    for name, g in (("sentinel2", seen), ("own_record", e[e.y.notna()])):
        rec["gate3"][name] = {**review.compare(g, "with", "without", u["bootstrap_draws"], u["seed"]), "mornings": len(g), "snowy": int(g.y.sum()),
                              "with_vs_published": review.compare(g, "with", "alike", u["bootstrap_draws"], u["seed"])["skill"],
                              "newer_than_last_look": review.compare(g[g.radar_age < g.read_age], "with", "without", u["bootstrap_draws"], u["seed"])}
    s = rec["gate3"]["sentinel2"]
    rec["gate3"]["pass"] = s["skill"] >= 0.02 and s["skill_95pct"][0] > 0
    print(json.dumps(rec["gate3"], indent=1), flush=True)

    # Added after the result was seen: how radar brightness moves with the snow that Sentinel-2 saw later the same day or the next morning
    s2 = pd.read_csv(DATA / "sentinel2.csv.gz", parse_dates=["date"]).query("valid_fraction >= 0.7")
    change = {}
    for days_later in (0, 1):
        m = f.merge(s2.assign(date=s2.date - pd.Timedelta(days=days_later))[[*KEY, "snow_share"]], on=KEY)
        groups = m.groupby(pd.cut(m.snow_share, [-1, 0, 0.05, 0.3, 0.6, 1], labels=["none", "under 5%", "5 to 30%", "30 to 60%", "over 60%"]), observed=True)
        change[f"seen_{days_later}_days_later"] = {k: {"passes": len(g), "days": int(g.date.nunique()), "vv_db": round(float(g.vv_mean.mean()), 2), "vh_db": round(float(g.vh_mean.mean()), 2),
                                                      "cells_2db_darker": round(float(g.vv_drop2.mean()), 3)} for k, g in groups}
    rec["afterthought_brightness"] = change
    print(json.dumps(change, indent=1), flush=True)
    (DATA / "radar1.json").write_text(json.dumps(rec, indent=1, default=float) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
