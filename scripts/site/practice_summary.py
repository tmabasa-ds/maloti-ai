"""Write web/data/practice.json: the 24 development winters and their scores, for the website.

Reads only what is committed in data/practice and protocol/protocol.json, so the site cannot drift from the published scores.

    python scripts/site/practice_summary.py
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from maloti.dataset import label
from maloti.protocol import load_protocol

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "practice"
RIVALS = ("raw_forecast", "satellite", "satellite_weather", "seasonal")
PARTS = {"unseen_winter": "all", "unseen_winter_and_place": "unseen_places", "operational_only": "recent"}
BANDS = (0, 2000, 2500, 2750, 3000, 9000)


def build() -> dict:
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    ep = proto["endpoint"]
    scores = json.loads((DATA / "scores.json").read_text(encoding="utf-8"))
    sites = pd.read_csv(DATA / "sites.csv")
    obs = pd.read_csv(DATA / "labels.csv.gz", parse_dates=["date"])
    if obs.date.dt.year.max() >= min(s.test_year for s in proto.stages):
        raise SystemExit("A test winter must not be in the development labels")
    obs["y"] = label(obs, "snow_pixel_share", ep)
    clear = obs[obs.y.notna()].merge(sites[["site_id", "elevation_m"]], on="site_id", validate="m:1")
    snow = clear[clear.y == 1]
    lo, hi = ep["season_months"]
    bands = []
    for a, b in zip(BANDS, BANDS[1:], strict=False):
        at = clear[(clear.elevation_m >= a) & (clear.elevation_m < b)]
        bands.append({"from_m": a, "to_m": b, "sites": int(at.site_id.nunique()), "clear": len(at), "snowy": int(at.y.sum())})
    per_site = snow.groupby("site_id").size()
    gain = {}
    for part, name in PARTS.items():
        found = {c["against"]: c for c in scores[part]["comparisons"] if c["model"] == "maloti"}
        gain[name] = {r: {"removed": round(found[r]["skill"], 4), "range": [round(v, 4) for v in found[r]["skill_95pct"]], "better": found[r]["winters_better"],
                          "winters": found[r]["winters"]} for r in RIVALS}
    each = {w["year"]: w for w in scores["maloti_error_removed_by_winter"]}
    return {
        "schema": "maloti.practice-site/1",
        "plan": {"version": proto.version, "sha256": proto.sha256},
        "label": {"ndsi_min": ep["ndsi_snow_min"], "snow_fraction_min": ep["snow_fraction_min"], "clear_min": ep["valid_fraction_min"]},
        "clear_share": round(len(clear) / len(obs), 4),
        "winters": [{"year": w["year"], "clear": w["clear_site_days"], "snowy": w["snow_site_days"], "spells": w["spells"],
                     **{r: round(each[w["year"]][r], 4) for r in RIVALS[:3]}} for w in scores["winters"]],
        "months": [int((snow.date.dt.month == m).sum()) for m in range(lo, hi + 1)],
        "bands": bands,
        "gain": gain,
        "reliability": [{k: round(r[k], 4) for k in ("n", "forecast", "observed")} for r in scores["reliability"]["maloti"]],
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
