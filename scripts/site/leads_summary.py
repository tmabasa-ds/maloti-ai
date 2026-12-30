"""Write web/data/leads.json: how accuracy holds up one to five days ahead, for the website, from data/practice/leads.json alone.

    python scripts/site/leads_summary.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = {"maloti": "alike", "noaa_terrain": "noaa_terrain_wide", "ecmwf": "ecmwf_terrain", "satellite": "satellite_wide"}


def build() -> dict:
    r = json.loads((ROOT / "data" / "practice" / "leads.json").read_text(encoding="utf-8"))
    out: dict = {"schema": "maloti.leads-site/1", "winters": [r["winters"][0], r["winters"][-1]], "days_ahead_passed": r["leads"]["all"]["horizon"]}
    for kind, v in r["leads"].items():
        rows = []
        for lead, b in v["by_lead"].items():
            j = b["sentinel2"]
            rows.append({"days": int(lead), "gain": {n: round(1 - j["error"][m] / j["error"]["usual"], 4) for n, m in NAMES.items()},
                         "over": {n: {"removed": round(j["over"][NAMES[n]]["removed"], 4), "range": [round(x, 4) for x in j["over"][NAMES[n]]["removed_95pct"]]} for n in ("noaa_terrain", "ecmwf")},
                         "right": round(j["calls"]["alike"]["right"], 4), "caught": round(j["calls"]["alike"]["caught"], 4)})
        out[kind] = {"mornings": j["mornings"], "snowy": j["snowy"], "leads": rows}
    return out


if __name__ == "__main__":
    path = ROOT / "web" / "data" / "leads.json"
    path.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8")[:900])
