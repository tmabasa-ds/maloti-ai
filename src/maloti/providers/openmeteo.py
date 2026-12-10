"""Open-Meteo Single Runs retrieval. Strict contract checks, a provenance sidecar per request, and no fallback to other data."""
from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from maloti import __version__
from maloti.protocol import Protocol
from maloti.schemas import validate_sites
from maloti.util import write_text_atomic

ENDPOINT = "https://single-runs-api.open-meteo.com/v1/forecast"
HEADERS = {"User-Agent": f"maloti-ai-research/{__version__}"}
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
VARS = ["temperature_2m", "snowfall", "snow_depth", "precipitation", "relative_humidity_2m", "wind_speed_10m"]
# Expected provider units. Edit here if the smoke test shows a harmless spelling difference.
EXPECTED_UNITS = {"snowfall": ("cm",), "snow_depth": ("m",), "precipitation": ("mm",), "relative_humidity_2m": ("%",),
                  "wind_speed_10m": ("km/h",), "temperature_2m": ("°C", "C", "celsius")}


def check_units(units: dict) -> None:
    bad = {k: units.get(k) for k, ok in EXPECTED_UNITS.items() if units.get(k) not in ok}
    if bad:
        raise ValueError(f"Unexpected units {bad}")


def summarize(hourly: dict, target, proto: Protocol) -> dict:
    """Collapse the fixed forecast window for target day D into one row. Missing or duplicate hours are errors, never imputed.
    The window is fixed relative to the target day for every lead time; only the run it comes from moves earlier."""
    fc = proto["forecast"]
    f = pd.DataFrame(hourly)
    f["time"] = pd.to_datetime(f.time, utc=True)
    t = pd.Timestamp(target)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    init = t - pd.Timedelta(days=1) + pd.Timedelta(hours=fc["run_hour_utc"])
    expected = pd.date_range(init + pd.Timedelta(hours=fc["window_start_hour_after_run"]), t + pd.Timedelta(hours=fc["window_end_hour_on_target_day"]), freq="h")
    if f.time.duplicated().any():
        raise ValueError("Duplicate forecast hours")
    f = f.set_index("time").reindex(expected)
    if f[VARS].isna().any().any():
        raise ValueError("Missing forecast hours/variables; no imputation")
    temp = f.temperature_2m
    return dict(snowfall_cm=f.snowfall.sum(), depth_end_m=f.snow_depth.iloc[-1], depth_start_m=f.snow_depth.iloc[0], temp_min_c=temp.min(),
                temp_mean_c=temp.mean(), positive_degree_hours=temp.clip(lower=0).sum(), precip_mm=f.precipitation.sum(),
                humidity_mean=f.relative_humidity_2m.mean(), wind_mean=f.wind_speed_10m.mean())


def get_with_retry(params: dict, attempts: int = 4, backoff: float = 5.0):
    """GET with exponential backoff on rate limits, server errors, timeouts and dropped connections. Other errors fail at once."""
    for attempt in range(attempts):
        last = attempt == attempts - 1
        try:
            response = requests.get(ENDPOINT, params=params, timeout=120, headers=HEADERS)
        except (requests.ConnectionError, requests.Timeout):
            if last:
                raise
        else:
            if response.status_code not in RETRY_STATUS or last:
                response.raise_for_status()
                return response
        time.sleep(backoff * 2**attempt)
    raise AssertionError("unreachable")


def read_cache(file: Path):
    """A cache file that is missing or unreadable counts as a miss, so an interrupted earlier run can never block a rerun."""
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run_for(target, proto: Protocol, lead_days: int) -> str:
    """The run a forecast for target day D comes from: 00 UTC (protocol run hour) on day D minus the lead."""
    return (pd.Timestamp(target) - pd.Timedelta(days=lead_days)).strftime(f"%Y-%m-%dT{proto['forecast']['run_hour_utc']:02d}:00")


def fetch(proto: Protocol, sites_path, start, end, output, cache, pause: float = 2.0, limit: int | None = None, lead_days: int | None = None) -> None:
    lead = proto.lead_days_primary if lead_days is None else int(lead_days)
    if lead not in (proto.lead_days_primary, *proto.lead_days_secondary):
        raise ValueError(f"Lead {lead} days is not in the protocol (primary {proto.lead_days_primary}, secondary {list(proto.lead_days_secondary)})")
    sites = validate_sites(pd.read_csv(sites_path))
    out, cache = Path(output), Path(cache)
    out.parent.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    lo, hi = proto["endpoint"]["season_months"]
    dates = [d for d in pd.date_range(start, end) if lo <= d.month <= hi]
    if limit:
        dates = dates[:limit]
    model = proto["forecast"]["model"]
    rows, errors = [], []
    for d in dates:
        run = run_for(d, proto, lead)
        params = dict(latitude=",".join(sites.latitude.astype(str)), longitude=",".join(sites.longitude.astype(str)), hourly=",".join(VARS), models=model,
                      run=run, forecast_days=lead + 1, timezone="GMT", temperature_unit="celsius", wind_speed_unit="kmh", precipitation_unit="mm")
        key = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:20]
        file = cache / f"{key}.json"
        try:
            payload = read_cache(file)
            if payload is None:
                response = get_with_retry(params)
                payload = response.json()
                if isinstance(payload, dict) and payload.get("error"):
                    raise ValueError(payload)
                # Provenance first: the payload file is what marks a cache hit, so a crash between the two writes just refetches.
                write_text_atomic(cache / f"{key}.meta.json", json.dumps(dict(
                    url=response.url, params=params, retrieved_utc=datetime.now(UTC).isoformat(timespec="seconds"), status=response.status_code,
                    response_sha256=hashlib.sha256(response.content).hexdigest(), maloti_version=__version__), indent=2))
                write_text_atomic(file, json.dumps(payload))
                time.sleep(pause)
            records = payload if isinstance(payload, list) else [payload]
            if len(records) != len(sites):
                raise ValueError("Unexpected location count")
            daily = []
            for i, (site, rec) in enumerate(zip(sites.itertuples(), records, strict=True)):
                if "location_id" in rec and rec["location_id"] != i:
                    raise ValueError("Location order mismatch")
                if abs(rec["latitude"] - site.latitude) > 0.25 or abs(rec["longitude"] - site.longitude) > 0.25:
                    raise ValueError("Unexpected forecast grid coordinate")
                check_units(rec["hourly_units"])
                daily.append(dict(site_id=site.site_id, date=d.strftime("%Y-%m-%d"), lead_days=lead, run_utc=run, model=model, source_hash=key, grid_lat=rec["latitude"],
                                  grid_lon=rec["longitude"], api_elevation_m=rec.get("elevation", np.nan), **summarize(rec["hourly"], d, proto)))
            rows.extend(daily)
            print(d.date(), len(daily), flush=True)
        except (requests.RequestException, ValueError, KeyError) as e:
            errors.append({"date": str(d.date()), "error": str(e)})
            print("FAILED", d.date(), e, flush=True)
            if len(errors) >= 3 and not rows:
                break
    write_text_atomic(out.with_suffix(".errors.json"), json.dumps(errors, indent=2))
    if errors or not rows:
        # Never write the final CSV from an incomplete retrieval, so it cannot be analysed by accident.
        if rows:
            pd.DataFrame(rows).to_csv(out.with_suffix(".partial.csv"), index=False)
        raise SystemExit("Incomplete retrieval. Inspect errors; rerun the same command to reuse cached successful responses.")
    pd.DataFrame(rows).to_csv(out, index=False)
