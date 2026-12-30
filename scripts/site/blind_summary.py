"""Write web/data/blind.json: the blind test on 2025 and 2026, for the website, from data/practice/blind_test.json alone.

    python scripts/site/blind_summary.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RIVALS = {"noaa_terrain": "noaa_terrain_wide", "satellite": "satellite_wide", "raw_forecast": "raw_forecast"}
FROZEN = {"utc": "2026-12-29T20:53:51Z", "commit": "0f54d57", "log": "https://search.sigstore.dev?logIndex=4635523471"}
OPENED = {"utc": "2026-12-29T20:56:44Z", "commit": "cc7195a"}


def build() -> dict:
    r = json.loads((ROOT / "data" / "practice" / "blind_test.json").read_text(encoding="utf-8"))
    gain = lambda g: {"removed": round(g["removed"], 4), "range": [round(v, 4) for v in g["removed_95pct"]]}  # noqa: E731
    out = {}
    for k, j in r["judges"].items():
        agency = r["ecmwf"][k]
        best = min(("ecmwf", "ecmwf_ens"), key=lambda m: agency["error"][m])  # the stronger of ECMWF's main forecast and its ensemble on this judge
        out[k] = {"mornings": j["mornings"], "snowy": j["snowy"], "snowy_days": j["snowy_days"],
                  "gain": {**{n: gain(j["over"][c]) for n, c in RIVALS.items()}, "ecmwf": gain(agency["over"][best])},
                  "calls": {n: {q: round(j["calls"][c][q], 4) for q in ("called", "right", "caught")} for n, c in {"maloti": "alike", "noaa_terrain": "noaa_terrain_wide"}.items()},
                  "error": {n: round(j["error"][c], 4) for n, c in {"maloti": "alike", "noaa_terrain": "noaa_terrain_wide"}.items()},
                  "winters": {w: {"snowy": v["snowy"], "noaa_terrain": round(v["removed"]["noaa_terrain_wide"], 4)} for w, v in j["by_winter"].items()}}
    return {"schema": "maloti.blind-site/1", "verdict": r["verdict"], "model_sha256": r["model"], "frozen": FROZEN, "opened": OPENED, "judges": out}


if __name__ == "__main__":
    path = ROOT / "web" / "data" / "blind.json"
    path.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
