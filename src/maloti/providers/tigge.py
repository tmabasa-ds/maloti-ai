"""ECMWF control forecasts from the TIGGE archive (ECMWF Data Store, dataset `tigge-forecasts`).

ECMWF's TIGGE contribution is CC BY 4.0 (commercial use allowed, attribution required) and reaches back to 2006, so it can supply
fixed-run forecasts for seasons the Open-Meteo Single Runs archive (from March 2024) does not hold. It is 6-hourly, so the
protocol window (hours 1 to 30 after the 00 UTC run, for a 1 day lead) is summarised from the steps that bracket it:

- snowfall and precipitation: accumulated field at the window end minus the window start (exact for accumulations),
- minimum temperature: the 6-hourly minimum field (mn2t6) over the window steps (exact up to the 6-hour period edges),
- mean temperature, humidity, wind and positive degree hours: time-weighted (trapezoid) over the 6-hourly instants,
- snow depth: TIGGE carries snow water equivalent only, converted to depth with the fixed density in the protocol.

Every conversion is a protocol parameter, so it is frozen with the rest. Decoding needs eccodes (`pip install -e .[data]`).
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import __version__
from maloti.protocol import Protocol
from maloti.schemas import validate_sites
from maloti.util import write_text_atomic

DATASET = "tigge-forecasts"
API_URL = "https://ecds.ecmwf.int/api"
# TIGGE parameter ids (https://confluence.ecmwf.int/display/TIGGE/Parameters)
INSTANT = {"2t": 167, "2d": 168, "10u": 165, "10v": 166, "sd": 228141}
PERIOD = {"sf": 228144, "tp": 228228, "mn2t6": 122}
AREA_PAD_DEG = 0.5


def window_steps(proto: Protocol, lead_days: int) -> list[int]:
    """6-hourly steps from the run that bracket the protocol window for target day D: from the step at or before the window start
    to the step at or after the window end. For lead 1 with a 01-30 h window this is 0, 6, ..., 30."""
    fc = proto["forecast"]
    start = 24 * (lead_days - 1) + fc["window_start_hour_after_run"] - 1  # hourly values are accumulations over the preceding hour
    end = 24 * lead_days + fc["window_end_hour_on_target_day"]
    s0, s1 = 6 * (start // 6), 6 * -(-end // 6)
    if s1 - s0 != end - start:
        raise ValueError(f"Window {start}-{end} h does not fall on 6-hourly steps")
    return list(range(s0, s1 + 1, 6))


def relative_humidity(t_c: np.ndarray, td_c: np.ndarray) -> np.ndarray:
    """Magnus formula over water, in percent."""
    a, b = 17.625, 243.04
    return np.clip(100 * np.exp(a * td_c / (b + td_c) - a * t_c / (b + t_c)), 0, 100)


def _trapezoid_mean(steps, values) -> float:
    x, y = np.asarray(steps, dtype=float), np.asarray(values, dtype=float)
    return float(((y[1:] + y[:-1]) / 2 * np.diff(x)).sum() / (x[-1] - x[0]))


def summarize(fields: dict[str, dict[int, float]], steps: list[int], proto: Protocol) -> dict:
    """One protocol row from 6-hourly fields at one grid point. `fields[name][step]` holds the value; a missing value is an error."""
    t = proto["tigge"]
    for name in (*INSTANT, "sf", "tp"):
        missing = [s for s in steps if s not in fields.get(name, {}) and not (s == 0 and name in ("sf", "tp"))]
        if missing:
            raise ValueError(f"{name} missing at steps {missing}; no imputation")
    if any(s not in fields.get("mn2t6", {}) for s in steps[1:]):
        raise ValueError("mn2t6 missing; no imputation")
    acc = lambda name, s: 0.0 if s == 0 else fields[name][s]  # noqa: E731  accumulations are zero at step 0
    temp = np.array([fields["2t"][s] for s in steps]) - 273.15
    dew = np.array([fields["2d"][s] for s in steps]) - 273.15
    wind = np.hypot([fields["10u"][s] for s in steps], [fields["10v"][s] for s in steps]) * 3.6
    swe = np.array([fields["sd"][s] for s in steps])  # kg m-2 = mm of water
    snow_water_mm = max(acc("sf", steps[-1]) - acc("sf", steps[0]), 0.0)
    hours = float(steps[-1] - steps[0])
    return dict(snowfall_cm=snow_water_mm * t["snowfall_cm_per_mm_water"],
                depth_end_m=max(swe[-1], 0.0) / t["snow_density_kg_m3"], depth_start_m=max(swe[0], 0.0) / t["snow_density_kg_m3"],
                temp_min_c=float(min(fields["mn2t6"][s] for s in steps[1:]) - 273.15), temp_mean_c=_trapezoid_mean(steps, temp),
                positive_degree_hours=_trapezoid_mean(steps, np.clip(temp, 0, None)) * hours,
                precip_mm=max(acc("tp", steps[-1]) - acc("tp", steps[0]), 0.0),
                humidity_mean=_trapezoid_mean(steps, relative_humidity(temp, dew)), wind_mean=_trapezoid_mean(steps, wind))


def requests_for(run_dates: list[pd.Timestamp], steps: list[int], sites: pd.DataFrame, grid: float) -> list[dict]:
    """Two requests per run-date chunk: instantaneous fields at every step, period fields at steps after 0."""
    area = [round(sites.latitude.max() + AREA_PAD_DEG, 2), round(sites.longitude.min() - AREA_PAD_DEG, 2),
            round(sites.latitude.min() - AREA_PAD_DEG, 2), round(sites.longitude.max() + AREA_PAD_DEG, 2)]
    base = {"class": "ti", "expver": "prod", "origin": "ecmf", "type": "cf", "levtype": "sfc", "time": "00:00:00",
            "grid": f"{grid}/{grid}", "area": "/".join(map(str, area)),
            "date": f"{run_dates[0]:%Y-%m-%d}/{run_dates[-1]:%Y-%m-%d}"}
    period_steps = [s for s in steps if s > 0]
    return [dict(base, param="/".join(str(v) for v in INSTANT.values()), step="/".join(map(str, steps))),
            dict(base, param="/".join(str(v) for v in PERIOD.values()), step="/".join(map(str, period_steps)))]


def decode(grib_path: Path, sites: pd.DataFrame) -> tuple[dict, dict]:
    """{(run_date, site_id): {short_name: {step: value}}} at the grid point nearest each site, plus the grid point used per site."""
    import eccodes

    out, points = {}, {}
    with open(grib_path, "rb") as f:
        while (gid := eccodes.codes_grib_new_from_file(f)) is not None:
            try:
                name = eccodes.codes_get(gid, "shortName")
                step = int(eccodes.codes_get(gid, "endStep"))
                run = pd.Timestamp(str(eccodes.codes_get(gid, "dataDate")))
                lats = eccodes.codes_get_array(gid, "latitudes")
                lons = eccodes.codes_get_array(gid, "longitudes")
                vals = eccodes.codes_get_values(gid)
                missing = eccodes.codes_get(gid, "missingValue")
            finally:
                eccodes.codes_release(gid)
            for s in sites.itertuples():
                i = int(np.argmin((lats - s.latitude) ** 2 + (lons - s.longitude) ** 2))
                if abs(lats[i] - s.latitude) > 0.25 or abs(lons[i] - s.longitude) > 0.25:
                    raise ValueError("Unexpected forecast grid coordinate")
                points[s.site_id] = (float(lats[i]), float(lons[i]))
                if vals[i] != missing:
                    out.setdefault((run, s.site_id), {}).setdefault(name, {})[step] = float(vals[i])
    return out, points


def retrieve(request: dict, target: Path, key: str | None, attempts: int = 4) -> None:
    import cdsapi

    client = cdsapi.Client(url=API_URL, key=key, quiet=True, progress=False) if key else cdsapi.Client(url=API_URL, quiet=True, progress=False)
    for attempt in range(attempts):
        try:
            client.retrieve(DATASET, request, str(target))
            return
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(30 * 2**attempt)


def fetch(proto: Protocol, sites_path, start, end, output, cache, lead_days: int | None = None, key: str | None = None, chunk_days: int = 31) -> None:
    """Fixed-run TIGGE control forecasts for every season day in [start, end], one CSV in the same shape as the Open-Meteo fetch."""
    lead = proto.lead_days_primary if lead_days is None else int(lead_days)
    if lead not in (proto.lead_days_primary, *proto.lead_days_secondary):
        raise ValueError(f"Lead {lead} days is not in the protocol")
    t = proto["tigge"]
    sites = validate_sites(pd.read_csv(sites_path))
    out, cache = Path(output), Path(cache)
    out.parent.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)
    lo, hi = proto["endpoint"]["season_months"]
    targets = [d for d in pd.date_range(start, end) if lo <= d.month <= hi]
    runs = sorted({d - pd.Timedelta(days=lead) for d in targets})
    steps = window_steps(proto, lead)
    values, points = {}, {}
    # Contiguous runs only (a request never spans the off-season), at most `chunk_days` per request.
    chunks, current = [], []
    for r in runs:
        if current and (r - current[-1] != pd.Timedelta(days=1) or len(current) == chunk_days):
            chunks.append(current)
            current = []
        current.append(r)
    chunks += [current] if current else []
    for chunk in chunks:
        for req in requests_for(chunk, steps, sites, t["grid_deg"]):
            h = hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:20]
            grib = cache / f"tigge_{h}.grib"
            if not grib.exists():
                part = grib.with_suffix(".part")
                retrieve(req, part, key)
                write_text_atomic(cache / f"tigge_{h}.meta.json", json.dumps(dict(
                    dataset=DATASET, request=req, retrieved_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                    sha256=hashlib.sha256(part.read_bytes()).hexdigest(), maloti_version=__version__, licence="CC BY 4.0 (ECMWF, TIGGE)"), indent=2))
                part.replace(grib)
            v, p = decode(grib, sites)
            for k, f in v.items():
                for name, by_step in f.items():
                    values.setdefault(k, {}).setdefault(name, {}).update(by_step)
            points.update(p)
            print(f"{chunk[0].date()}..{chunk[-1].date()} {req['param']}", flush=True)
    rows, errors = [], []
    for d in targets:
        run = d - pd.Timedelta(days=lead)
        for s in sites.itertuples():
            fields = values.get((run, s.site_id), {})
            try:
                row = summarize(fields, steps, proto)
            except (ValueError, KeyError) as e:
                errors.append({"date": str(d.date()), "site_id": s.site_id, "error": str(e)})
                continue
            rows.append(dict(site_id=s.site_id, date=d.strftime("%Y-%m-%d"), lead_days=lead, run_utc=run.strftime("%Y-%m-%dT00:00"),
                             model=proto["forecast"]["model"], source_hash="tigge", grid_lat=points[s.site_id][0], grid_lon=points[s.site_id][1],
                             api_elevation_m=np.nan, **row))
    write_text_atomic(out.with_suffix(".errors.json"), json.dumps(errors, indent=2))
    if errors or not rows:
        if rows:
            pd.DataFrame(rows).to_csv(out.with_suffix(".partial.csv"), index=False)
        raise SystemExit(f"Incomplete retrieval ({len(errors)} site-days missing). Inspect {out.with_suffix('.errors.json')}; rerun to reuse the cache.")
    pd.DataFrame(rows).to_csv(out, index=False)
