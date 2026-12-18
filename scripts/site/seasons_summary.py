"""Summarise the satellite snow labels of every development season (2016 to 2024) for the website.

Reads the MODIS labels committed in data/dev_earlier and data/dev2024 and writes web/data/seasons.json. Labels use the
protocol's own rule (maloti.dataset.label), so the counts match data/dev_earlier/EVENTS.md and what `maloti dev` sees.
Sealed test seasons are never read. Forecast coverage comes from an optional TIGGE ledger (cache/tigge_jobs.json).

    python scripts/site/seasons_summary.py [--ledger path/to/tigge_jobs.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from maloti.dataset import label  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

YEARS = list(range(2016, 2025))


def season_file(year: int) -> Path:
    return ROOT / ("data/dev2024" if year == 2024 else "data/dev_earlier") / f"maloti_snow_{year}.csv"


def forecast_coverage(ledger: Path | None, cache: Path | None) -> dict | None:
    if not ledger or not ledger.exists():
        return None
    jobs = json.loads(ledger.read_text())
    months: dict[str, set] = {}
    for h, j in jobs.items():
        r = j["request"]
        start = r["date"].split("/")[0]
        month = start[:7] if not start.endswith(("-30", "-31")) else (pd.Timestamp(start) + pd.Timedelta(days=1)).strftime("%Y-%m")
        done = (cache or ledger.parent).joinpath(f"tigge_{h}.grib").exists()
        months.setdefault(month, set()).add(done)
    full = sorted(m for m, s in months.items() if s == {True})
    return {"months_total": len(months), "months_in": len(full), "months": {m: (s == {True}) for m, s in sorted(months.items())},
            "checked_utc": datetime.fromtimestamp(ledger.stat().st_mtime, UTC).isoformat(timespec="minutes")}


def previous_forecasts(out: Path) -> dict | None:
    """Without a ledger, keep the forecast coverage the last run wrote."""
    try:
        return json.loads(out.read_text()).get("forecasts")
    except (OSError, ValueError):
        return None


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--ledger", type=Path)
    a.add_argument("--out", type=Path, default=ROOT / "web" / "data" / "seasons.json")
    a = a.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    ep = proto["endpoint"]
    sealed = {int(s["test_year"]) for s in proto["splits"]["stages"]}
    sites = pd.read_csv(ROOT / "data/dev2024/maloti_sites.csv")
    seasons, per_site, events = [], {s: {} for s in sites.site_id}, []
    for y in YEARS:
        if y in sealed:
            raise SystemExit(f"{y} is a sealed test season")
        d = pd.read_csv(season_file(y), parse_dates=["date"])
        d = d[d.date.dt.month.between(*ep["season_months"])]
        d["y"] = label(d, "snow_pixel_share", ep)
        d["y10"] = label(d, "snow_pixel_share_ndsi10", ep)
        ev = d[d.y == 1]
        seasons.append({
            "year": y, "site_days": int(len(d)), "clear": int(d.y.notna().sum()), "events": int(len(ev)),
            "event_dates": int(ev.date.nunique()), "events_ndsi10": int((d.y10 == 1).sum()),
            "by_month": {int(m): int((ev.date.dt.month == m).sum()) for m in range(ep["season_months"][0], ep["season_months"][1] + 1)},
        })
        for sid, g in d.groupby("site_id"):
            per_site[sid][y] = int((g.y == 1).sum())
        for (date, g) in ev.groupby("date"):
            events.append({"date": f"{date:%Y-%m-%d}", "sites": sorted(g.site_id.tolist())})
    out = {
        "schema": "maloti.seasons/1",
        "generated_utc": datetime.now(UTC).isoformat(timespec="minutes"),
        "protocol_version": proto["protocol_version"],
        "label": {"ndsi_min": ep["ndsi_snow_min"], "snow_fraction_min": ep["snow_fraction_min"], "clear_min": ep["valid_fraction_min"],
                  "months": ep["season_months"], "source": "MODIS Terra MOD10A1.061 (NASA NSIDC), via Microsoft Planetary Computer and Google Earth Engine"},
        "power_min_events": int(proto["gates"]["min_events"]),
        "seasons": seasons,
        "sites": [{"site_id": r.site_id, "elevation_m": round(float(r.elevation_m)), "latitude": r.latitude, "longitude": r.longitude,
                   "events": per_site[r.site_id]} for r in sites.itertuples()],
        "event_days": events,
        "forecasts": forecast_coverage(a.ledger, None) or previous_forecasts(a.out),
    }
    a.out.write_text(json.dumps(out, indent=1, default=lambda o: int(o) if isinstance(o, np.integer) else str(o)) + "\n")
    tot = sum(s["events"] for s in seasons)
    print(f"wrote {a.out}: {len(seasons)} seasons, {tot} events at NDSI {ep['ndsi_snow_min']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
