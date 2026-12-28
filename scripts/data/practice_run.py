"""Build the features and score every model on the development winters.

    python scripts/data/practice_run.py --gefs-dir /path/to/gefs --out data/practice/scores.json

`--gefs-dir` holds the files written by gefs_season.py. Features are cached beside them.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from maloti import mountain, practice
from maloti.protocol import load_protocol
from maloti.providers import gefs

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "practice"


def features(gefs_dir: Path, sites: pd.DataFrame) -> pd.DataFrame:
    oro = pd.read_csv(DATA / "gefs_orography.csv", index_col=0).to_numpy()
    files = sorted(gefs_dir.glob("gefs_[0-9][0-9][0-9][0-9].npz"))
    if not files:
        raise SystemExit(f"No forecast files in {gefs_dir}")
    print("winters with forecasts:", [gefs.season_of(f) for f in files], flush=True)
    return pd.concat([mountain.season_features(f, sites, oro) for f in files], ignore_index=True)


def summary(p: pd.DataFrame, proto) -> dict:
    u = proto["uncertainty"]
    names = [n for n in (*practice.MODELS, *practice.ROUND_2) if n in p]
    pairs = [("weather_only", "seasonal"), ("mountain", "weather_only"), ("mountain", "terrain_fixed"), ("mountain", "weather_site_habit"), ("mountain", "raw_forecast"),
             ("mountain_trees", "weather_only"), ("persistence", "weather_only"), ("satellite", "persistence"), ("satellite_weather", "satellite"),
             ("maloti", "satellite"), ("maloti", "satellite_weather"), ("maloti", "weather_only"), ("maloti", "raw_forecast"), ("maloti", "seasonal")]
    pairs = [q for q in pairs if set(q) <= set(names)]
    return {"scores": practice.scores(p, names), "comparisons": [practice.compare(p, m, a, u["bootstrap_draws"], u["seed"]) for m, a in pairs]}


def by_winter(p: pd.DataFrame, rivals=("raw_forecast", "satellite", "satellite_weather")) -> list[dict]:
    """Share of each rival's Brier error that the candidate removes, one winter at a time."""
    sq = pd.DataFrame({n: (p[n] - p.y) ** 2 for n in (practice.CANDIDATE, *rivals)}).groupby(p.winter).sum()
    return [{"year": int(y), **{r: float(1 - row[practice.CANDIDATE] / row[r]) for r in rivals}} for y, row in sq.iterrows()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--predictions", help="also save the out-of-sample predictions here")
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    u = proto["uncertainty"]
    sites = pd.read_csv(DATA / "sites.csv")
    obs = pd.read_csv(DATA / "labels.csv.gz")
    feats = features(Path(a.gefs_dir), sites)
    d = practice.table(sites, obs, feats, proto)
    print(f"{len(d)} clear site-days, {d.y.sum()} with snow, {d.winter.nunique()} winters", flush=True)
    main_p = practice.predict(d, proto)
    unseen = practice.predict(d, proto, region=practice.regions(sites))
    past = practice.predict(d, proto, only_past=True)
    loose = practice.table(sites, obs, feats, proto, share="snow_pixel_share_ndsi10")
    loose_p = practice.predict(loose, proto, names=["seasonal", "weather_only", "terrain_fixed", "mountain", *(f"{n}_{k}" for n in practice.ROUND_2 for k in ("logistic", "trees"))])
    core = set(sites.site_id[sites.core == 1])
    ev = main_p.groupby("winter").y.agg(["size", "sum"])
    rec = {"schema": "maloti.practice/1", "protocol_sha256": proto.sha256, "forecast": "NOAA GEFSv12, 5 members, next day",
           "label": "MODIS Terra MOD10A1.061, NDSI at least 0.4", "sites": int(d.site_id.nunique()), "winters": [
               {"year": int(y), "clear_site_days": int(r["size"]), "snow_site_days": int(r["sum"]), "spells": int(practice.spells(main_p)[y])} for y, r in ev.iterrows()],
           "unseen_winter": summary(main_p, proto), "unseen_winter_and_place": summary(unseen, proto), "past_winters_only": summary(past, proto),
           "core_sites_only": summary(main_p[main_p.site_id.isin(core)], proto), "high_sites_only": summary(main_p[~main_p.site_id.isin(core)], proto),
           "reforecast_only": summary(main_p[main_p.winter <= 2019], proto), "operational_only": summary(main_p[main_p.winter >= 2021], proto),
           "looser_label_ndsi_0_1": summary(loose_p, proto),
           "maloti_error_removed_by_winter": by_winter(main_p),
           "reliability": {n: practice.reliability(main_p, n) for n in ("weather_only", "satellite", "maloti")},
           "power": {f"{m}_vs_{x}": practice.power(main_p, m, x, (1, 2, 3, 4, 6), 1000, u["seed"])
                     for m, x in (("mountain", "weather_only"), ("maloti", "satellite"), ("maloti", "satellite_weather"), ("maloti", "raw_forecast"))}}
    Path(a.out).write_text(json.dumps(rec, indent=1), encoding="utf-8")
    if a.predictions:
        main_p.to_csv(a.predictions, index=False)
    for part in ("unseen_winter", "unseen_winter_and_place", "past_winters_only", "core_sites_only", "high_sites_only", "reforecast_only", "operational_only", "looser_label_ndsi_0_1"):
        print(f"\n{part}")
        for n, s in rec[part]["scores"].items():
            print(f"  {n:22s} brier {s['brier']:.5f}  auc {s['roc_auc']:.3f}  ap {s['average_precision']:.3f}  events {s['events']}/{s['n']}")
        for c in rec[part]["comparisons"]:
            print(f"  {c['model']} vs {c['against']}: {c['skill']:+.3f} [{c['skill_95pct'][0]:+.3f}, {c['skill_95pct'][1]:+.3f}] better in {c['winters_better']}/{c['winters']}")
    print(json.dumps(rec["power"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
