"""Write web/data/snowfall.json: the snowfall model's check on 2025 and 2026, for the website, from data/practice/snowfall3_check.json alone.

    python scripts/site/snowfall_summary.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CALLS = {"maloti": "alike", "ecmwf": "ecmwf_own", "noaa": "noaa_own"}
OVER = {"ecmwf": "ecmwf_own", "ecmwf_ens": "ecmwf_ens_own", "noaa": "noaa_own", "version2": "version2"}
SAME_METHOD = "ecmwf3"  # ECMWF's forecast put through our own method


def build() -> dict:
    j = json.loads((ROOT / "data" / "practice" / "snowfall3_check.json").read_text(encoding="utf-8"))["judges"]
    j, own = j["sentinel2"], j["own_record"]
    gain = lambda g: {"removed": round(g["removed"], 4), "range": [round(v, 4) for v in g["removed_95pct"]]}  # noqa: E731
    calls = lambda s: {n: {q: round(s["calls"][c][q], 4) for q in ("called", "right", "caught")} for n, c in CALLS.items()}  # noqa: E731
    over = lambda s: {n: gain(s["over"][c]) for n, c in OVER.items()}  # noqa: E731
    return {"schema": "maloti.snowfall-site/1", "cases": j["mornings"], "snowfalls": j["snowy"], "days": j["snowy_days"],
            "calls": calls(j),
            "over": over(j), "same_method": gain(j["over"][SAME_METHOD]),
            "own_record": {"snowfalls": own["snowy"], "calls": calls(own), "over": over(own)}}


if __name__ == "__main__":
    path = ROOT / "web" / "data" / "snowfall.json"
    path.write_text(json.dumps(build(), indent=1) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
