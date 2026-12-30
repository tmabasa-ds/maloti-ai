"""One small file for the website: the newest outlook, the days so far and the scores.

    python scripts/live/summary.py --store live
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from maloti import live


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args(argv)
    files = sorted((a.store / "outlooks").glob("2*.json"))
    if not files:
        return 0
    newest, log = json.loads(files[-1].read_text()), json.loads((a.store / "attested.json").read_text())
    s = json.loads((a.store / "scores.json").read_text())
    brief = lambda r: {"days": r["days"], "missed": len(r["missed"]), **{q: {j: {k: v for k, v in x.items() if k != "said"} for j, x in r[q].items()} for q in ("cover", "fell") if q in r}}  # noqa: E731
    days = []
    for f in files[-14:]:
        d = json.loads(f.read_text())
        entry = log.get(d["for"], {})
        days.append({"for": d["for"], "in_time": entry.get("in_time", False), "logged_at": entry.get("logged_at"), "url": entry.get("url"),
                     "highest": {m: max(x["cover"][m] for x in d["sites"]) for m in ("maloti", "ecmwf", "ecmwf_ens", "noaa")}})
    fell = lambda f: {"maloti": f["maloti"], "ecmwf": f.get("ecmwf3", f["ecmwf_taught"])}  # noqa: E731
    small = lambda x: {"id": x["id"], "cover": {m: x["cover"][m] for m in ("maloti", "ecmwf_ens", "noaa")}, "fell": fell(x["fell"])}  # noqa: E731
    out = {"schema": "maloti.live-site/1", "first_scored": f"{live.FIRST_SCORED:%Y-%m-%d}", "last_scored": f"{live.LAST_SCORED:%Y-%m-%d}", "published": len(files),
           "newest": {**{k: newest[k] for k in ("for", "kind", "made_at", "forecast_runs", "newest_image", "note")},
                      "sites": [small(x) for x in newest["sites"]]},
           "days": days, "rehearsal": brief(s["rehearsal"]), "live": brief(s["live"]), "verdict": s.get("verdict"), "made_at": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M:%SZ}"}
    (a.store / "latest.json").write_text(json.dumps(out, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
