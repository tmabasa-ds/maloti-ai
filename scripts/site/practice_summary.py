"""Write web/data/practice.json: the 24 development winters and their scores, for the website.

Reads only what is committed in data/practice and protocol/protocol.json, so the site cannot drift from the published scores.

    python scripts/site/practice_summary.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from maloti.protocol import load_protocol

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "practice"
RIVALS = ("noaa_terrain", "raw_forecast", "satellite", "no_terrain")
PARTS = ("all", "unseen_places", "recent", "sentinel2", "landsat")
BANDS = (0, 2000, 2500, 2750, 3000, 9000)


def build() -> dict:
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    ep = proto["endpoint"]
    scores = json.loads((DATA / "main_scores.json").read_text(encoding="utf-8"))
    sites = pd.read_csv(DATA / "sites.csv")
    obs = pd.read_csv(DATA / "snow_reading.csv.gz", parse_dates=["date"])
    if obs.date.dt.year.max() >= min(s.test_year for s in proto.stages):
        raise SystemExit("A test winter must not be in the development record")
    clear = obs[obs.snow.notna()].rename(columns={"snow": "y"}).merge(sites[["site_id", "elevation_m"]], on="site_id", validate="m:1")
    snow = clear[clear.y == 1]
    lo, hi = ep["season_months"]
    bands = []
    for a, b in zip(BANDS, BANDS[1:], strict=False):
        at = clear[(clear.elevation_m >= a) & (clear.elevation_m < b)]
        bands.append({"from_m": a, "to_m": b, "sites": int(at.site_id.nunique()), "clear": len(at), "snowy": int(at.y.sum())})
    per_site = snow.groupby("site_id").size()
    gain = {}
    for part in PARTS:
        found = scores[part]["gain"]
        gain[part] = {r: {"removed": round(found[r]["skill"], 4), "range": [round(v, 4) for v in found[r]["skill_95pct"]], "better": found[r]["winters_better"],
                          "winters": found[r]["winters"]} for r in RIVALS}
    referees = {k: {"mornings": scores[k]["site_mornings"], "snowy": scores[k]["snowy"], "said": round(scores[k]["average_forecast"], 4), "seen": round(scores[k]["how_often"], 4),
                    "snowy_days": scores[k]["snowy_days"], "calls": {n: {q: round(v, 4) for q, v in scores[k]["calls"][n].items()} for n in ("maloti", "noaa_terrain")}}
                for k in ("sentinel2", "landsat")}
    live, soon, storms, people = (json.loads((DATA / f).read_text(encoding="utf-8")) for f in ("round8_live.json", "round8_afternoon.json", "snowfall1_dates.json", "review_reports.json"))
    return {
        "schema": "maloti.practice-site/6",
        "plan": {"version": proto.version, "sha256": proto.sha256},
        "label": {"snow_fraction_min": ep["snow_fraction_min"], "clear_min": ep["valid_fraction_min"]},
        "clear_share": round(len(clear) / len(obs), 4),
        "winters": [{k: round(v, 4) if isinstance(v, float) else v for k, v in w.items()} for w in scores["winters"]],
        "months": [int((snow.date.dt.month == m).sum()) for m in range(lo, hi + 1)],
        "bands": bands,
        "gain": gain,
        "exam_winters": scores["exam_winters"],
        "referees": referees,
        "live": {"winters": live["scored"], "snowy_days": live["judges"]["sentinel2"]["snowy_days"],
                 "more_error": round(live["judges"]["sentinel2"]["error"]["eyes_viirs"] / live["judges"]["sentinel2"]["error"]["alike"] - 1, 4),
                 **{k: {"removed": round(g["skill"], 4), "range": [round(v, 4) for v in g["skill_95pct"]]}
                    for k, g in (("noaa", live["judges"]["sentinel2"]["gain"][0]), ("both", live["judges"]["sentinel2"]["gain"][2]), ("afternoon", soon["judges"]["sentinel2"]["gain"][0]))}},
        "storms": {"scored": storms["scored"], "found": {n: round(storms["found"]["0.05"][k], 4) for n, k in (("maloti", "blend_days"), ("noaa", "noaa"), ("height", "height_only"))}},
        "reports": {k: people[k] for k in ("strong", "other", "quiet_days")},
        "hidden_snow": scores["hidden_snow"],
        "reader": {k: {n: {q: round(x, 4) for q, x in s.items()} for n, s in v.items()} for k, v in scores["reader"].items()},
        "reliability": [{k: round(r[k], 4) for k in ("n", "forecast", "observed")} for r in scores["reliability"]],
        "sites": [{"site_id": s.site_id, "latitude": round(s.latitude, 4), "longitude": round(s.longitude, 4), "elevation_m": round(s.elevation_m),
                   "snowy": int(per_site.get(s.site_id, 0))} for s in sites.itertuples()],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "web" / "data" / "practice.json")
    a = ap.parse_args(argv)
    rec = build()
    a.out.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"{a.out}: {len(rec['winters'])} winters, {sum(w['snowy'] for w in rec['winters'])} snowy site-mornings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
