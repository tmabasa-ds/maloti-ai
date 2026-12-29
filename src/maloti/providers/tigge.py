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


_DECODED: dict = {}


def decode(grib_path: Path, sites: pd.DataFrame) -> tuple[dict, dict]:
    """{(run_date, site_id): {short_name: {step: value}}} at the grid point nearest each site, plus the grid point used per site."""
    memo = (str(grib_path), grib_path.stat().st_mtime_ns, tuple(sites.site_id), tuple(sites.latitude), tuple(sites.longitude))
    if memo not in _DECODED:
        _DECODED[memo] = _decode(grib_path, sites)
    return _DECODED[memo]


def _decode(grib_path: Path, sites: pd.DataFrame) -> tuple[dict, dict]:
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


UNAVAILABLE_MARKERS = ("damaged tape", "data unavailab", "no data", "not available")
# The Data Store rejects a job when the per-user queue for the dataset is full. That is not a fault of the request:
# it is resubmitted on a later pass and never counts towards the three-strikes limit.
QUEUE_FULL_MARKERS = ("maximum number queued requests", "request data sequentially")
# The Data Store holds about two queued jobs per user for this dataset and rejects the rest seconds later. Submitting the whole
# plan on every pass sent roughly 2,000 doomed requests per run (Dec 2026) without moving the queue any faster.
MAX_IN_FLIGHT = 2
# A dropped connection on our side (Wi-Fi off, DNS down, a laptop asleep) says nothing about the request. The job stays in
# the ledger with its id and is checked again on the next pass; it never counts towards the three-strikes limit.
NETWORK_MARKERS = ("max retries exceeded", "nameresolutionerror", "failed to resolve", "getaddrinfo failed",
                   "temporary failure in name resolution", "connection aborted", "connection reset", "connectionerror",
                   "read timed out", "connect timeout", "remotedisconnected")


def _is_network(message: str) -> bool:
    return any(m in message.lower() for m in NETWORK_MARKERS)


def _strikes(job: dict) -> int:
    """Failures that are the request's own fault: queue-full rejections and our own network drops are not."""
    return sum(1 for e in job.get("errors", []) if not _is_network(e) and not any(m in e.lower() for m in QUEUE_FULL_MARKERS))


def request_key(req: dict) -> str:
    return hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()[:20]


def _in_flight(jobs: dict) -> int:
    """Jobs the Data Store still holds for us: submitted, and not yet seen to finish."""
    return sum(1 for j in jobs.values() if j.get("request_id") and j.get("status") != "successful")


def _same_request(ours: dict, theirs: dict) -> bool:
    """Whether a job already in the Data Store asks for exactly this request (lets a rerun adopt jobs an earlier run left queued)."""
    norm = lambda v: "/".join(map(str, v)) if isinstance(v, list | tuple) else str(v)  # noqa: E731
    return all(norm(theirs.get(k, "")) == norm(v) for k, v in ours.items())


class Ledger:
    """Data Store jobs by request key, kept in the cache so a run that times out or is cancelled loses nothing.
    A rerun collects finished jobs instead of queueing them again."""

    def __init__(self, path: Path):
        self.path = path
        self.jobs: dict = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def save(self) -> None:
        write_text_atomic(self.path, json.dumps(self.jobs, indent=2, sort_keys=True))


def _client(key: str | None):
    from ecmwf.datastores import Client

    return Client(url=API_URL, key=key, progress=False, maximum_tries=10, retry_after=60) if key else Client(url=API_URL, progress=False, maximum_tries=10, retry_after=60)


def plan(proto: Protocol, sites: pd.DataFrame, start, end, lead: int, chunk_days: int = 31) -> tuple[list[pd.Timestamp], list[dict]]:
    """Target days in the season and the requests that cover their runs: contiguous runs only, at most `chunk_days` per request."""
    lo, hi = proto["endpoint"]["season_months"]
    targets = [d for d in pd.date_range(start, end) if lo <= d.month <= hi]
    runs = sorted({d - pd.Timedelta(days=lead) for d in targets})
    chunks, current = [], []
    for r in runs:
        if current and (r - current[-1] != pd.Timedelta(days=1) or len(current) == chunk_days):
            chunks.append(current)
            current = []
        current.append(r)
    chunks += [current] if current else []
    reqs = [req for chunk in chunks for req in requests_for(chunk, window_steps(proto, lead), sites, proto["tigge"]["grid_deg"])]
    return targets, reqs


def _dates(req: dict) -> list[pd.Timestamp]:
    a, b = req["date"].split("/")
    return list(pd.date_range(a, b))


def smaller(req: dict) -> list[dict]:
    """The same request in calendar months if it is longer than a month, otherwise in single days."""
    days = pd.DatetimeIndex(_dates(req))
    kind = "M" if _long(req) else "D"
    groups = [days[days.to_period(kind) == m] for m in days.to_period(kind).unique()]
    return [dict(req, date=f"{g[0]:%Y-%m-%d}/{g[-1]:%Y-%m-%d}") for g in groups]


def _long(req: dict) -> bool:
    return len(_dates(req)) > 31


def _existing_jobs(client) -> list[tuple[str, dict]]:
    """Jobs already in the Data Store for this account (queued, running or done), with their requests. Best effort."""
    out = []
    try:
        page, pages = client.get_jobs(limit=100, status=["accepted", "running", "successful"]), 0
        while page is not None and pages < 20:  # every page, so a long earlier run's jobs are all adopted
            for j in page.json.get("jobs", []):
                rid = j.get("jobID") or j.get("request_id")
                if rid and j.get("processID", DATASET) == DATASET:
                    out.append((rid, client.get_remote(rid).request))
            page, pages = getattr(page, "next", None), pages + 1
    except Exception as e:  # adoption only saves queue time; submitting again is always correct
        print(f"could not list existing jobs ({e}); submitting fresh", flush=True)
    return out


def collect(requests: list[dict], cache: Path, key: str | None, max_wait_min: float = 300, poll_s: float = 120, client=None,
            max_in_flight: int = MAX_IN_FLIGHT) -> dict:
    """Keep up to `max_in_flight` requests in the ECMWF queue, poll, and download what finishes, until all are settled or
    `max_wait_min` passes. Jobs an earlier run left in the queue are adopted, whatever the limit.
    A request ECMWF cannot serve because the data is unavailable (for example on a damaged tape) is split into single days;
    a single day it cannot serve is recorded as unavailable at source, never imputed.
    Returns {"files": {request key: path}, "unavailable": [dates], "pending": n}."""
    cache.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(cache / "tigge_jobs.json")
    client = client or _client(key)
    existing = None
    deadline = time.monotonic() + max_wait_min * 60
    while True:
        files, unavailable, pending, queue_full = {}, set(), 0, False
        stack = list(reversed(requests))
        while stack:
            req = stack.pop()
            h = request_key(req)
            grib = cache / f"tigge_{h}.grib"
            job = ledger.jobs.setdefault(h, {"request": req})
            if grib.exists():
                files[h] = grib
                continue
            if job.get("state") == "unavailable":
                unavailable.update(str(d.date()) for d in _dates(req))
                continue
            if job.get("state") == "split":
                stack.extend(reversed(job["parts"]))
                continue
            if not job.get("request_id"):
                if queue_full:  # the queue said it is full on this pass; wait for the next one
                    pending += 1
                    continue
                if existing is None:
                    existing = _existing_jobs(client)
                dead = set(job.get("expired_ids", []))
                match = next((rid for rid, theirs in existing if theirs and rid not in dead and _same_request(req, theirs)), None)
                if not match and _in_flight(ledger.jobs) >= max_in_flight:
                    pending += 1
                    continue
                try:
                    job["request_id"] = match or client.submit(DATASET, req).request_id
                except Exception as e:  # for example a per-user queue limit; try again on the next pass
                    print(f"could not submit {req['date']} yet: {str(e)[:200]}", flush=True)
                    full = any(m in str(e).lower() for m in QUEUE_FULL_MARKERS)
                    if not full and not _is_network(f"{type(e).__name__} {e}") and _long(req):
                        # ECMWF may refuse a request for being too large. Months are known to be accepted.
                        job.update(state="split", parts=smaller(req))
                        stack.extend(reversed(job["parts"]))
                        ledger.save()
                        print(f"asking month by month instead: {req['date']}", flush=True)
                        continue
                    queue_full = queue_full or full
                    pending += 1
                    continue
                job["status"] = "submitted"
                job["submitted_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
                ledger.save()
                print(f"{'adopted' if match else 'submitted'} {req['date']} params {req['param']}", flush=True)
            try:
                remote = client.get_remote(job["request_id"])
                status = remote.status
            except Exception as e:
                if not _is_network(f"{type(e).__name__} {e}"):
                    raise
                print(f"network trouble checking {req['date']}, will check again: {str(e)[:160]}", flush=True)
                pending += 1
                continue
            job["status"] = status
            if status == "successful":
                part = grib.with_suffix(".part")
                try:
                    remote.download(str(part))
                except Exception as e:
                    msg = f"{type(e).__name__} {e}"
                    if _is_network(msg):
                        print(f"network trouble downloading {req['date']}, will try again", flush=True)
                        pending += 1
                        continue
                    if "expired" not in msg.lower() and "404" not in msg:
                        raise
                    # The Data Store deletes results after a while. Forget that job, never adopt it again, and resubmit.
                    job.setdefault("expired_ids", []).append(job.pop("request_id"))
                    pending += 1
                    ledger.save()
                    print(f"results expired at ECMWF, resubmitting: {req['date']} params {req['param']}", flush=True)
                    continue
                write_text_atomic(cache / f"tigge_{h}.meta.json", json.dumps(dict(
                    dataset=DATASET, request=req, request_id=job["request_id"], retrieved_utc=datetime.now(UTC).isoformat(timespec="seconds"),
                    sha256=hashlib.sha256(part.read_bytes()).hexdigest(), maloti_version=__version__, licence="CC BY 4.0 (ECMWF, TIGGE)"), indent=2))
                part.replace(grib)
                files[h] = grib
                print(f"downloaded {req['date']} params {req['param']}", flush=True)
            elif status in ("failed", "rejected", "dismissed", "deleted"):
                try:
                    message = json.dumps(remote.get_results().json)
                except Exception as e:  # the Data Store returns the error text as an exception
                    message = str(e)
                if _is_network(message):  # we could not read why it ended; keep the job and look again next pass
                    print(f"network trouble reading {req['date']}, will check again", flush=True)
                    pending += 1
                    continue
                job.pop("request_id", None)
                if any(m in message.lower() for m in QUEUE_FULL_MARKERS):
                    job["queue_full_rejections"] = job.get("queue_full_rejections", 0) + 1
                    queue_full = True
                    pending += 1
                    ledger.save()
                    print(f"ECMWF queue full, will resubmit later: {req['date']} params {req['param']}", flush=True)
                    continue
                job.setdefault("errors", []).append(message[-2000:])
                days = _dates(req)
                if _long(req) or any(m in message.lower() for m in UNAVAILABLE_MARKERS):
                    if len(days) > 1:
                        job.update(state="split", parts=smaller(req))
                        stack.extend(reversed(job["parts"]))
                        why = "data unavailable at ECMWF" if any(m in message.lower() for m in UNAVAILABLE_MARKERS) else f"refused ({message[-200:]})"
                        print(f"{why}, retrying in {len(job['parts'])} parts: {req['date']} params {req['param']}", flush=True)
                    else:
                        job["state"] = "unavailable"
                        unavailable.add(str(days[0].date()))
                        print(f"unavailable at ECMWF: {req['date']} params {req['param']}", flush=True)
                elif _strikes(job) >= 3:
                    ledger.save()
                    raise RuntimeError(f"Request failed three times: {req['date']} params {req['param']}: {message[-500:]}")
                else:
                    pending += 1  # resubmitted on the next pass
            else:
                pending += 1
            ledger.save()
        if not pending or time.monotonic() >= deadline:
            return {"files": files, "unavailable": sorted(unavailable), "pending": pending}
        print(f"{pending} requests waiting in the ECMWF queue; next check in {poll_s:.0f} s", flush=True)
        time.sleep(poll_s)


def build(proto: Protocol, sites: pd.DataFrame, targets, lead: int, files: list[Path], unavailable: list[str], output: Path) -> dict:
    """Write the weather CSV for one season from downloaded files. Days ECMWF cannot supply are listed, never imputed."""
    steps = window_steps(proto, lead)
    values, points = {}, {}
    for grib in files:
        v, p = decode(grib, sites)
        for k, f in v.items():
            for name, by_step in f.items():
                values.setdefault(k, {}).setdefault(name, {}).update(by_step)
        points.update(p)
    gone = {pd.Timestamp(d) for d in unavailable}
    rows, errors, skipped = [], [], []
    for d in targets:
        run = d - pd.Timedelta(days=lead)
        if run in gone:
            skipped.append(str(d.date()))
            continue
        for s in sites.itertuples():
            try:
                row = summarize(values.get((run, s.site_id), {}), steps, proto)
            except (ValueError, KeyError) as e:
                errors.append({"date": str(d.date()), "site_id": s.site_id, "error": str(e)})
                continue
            rows.append(dict(site_id=s.site_id, date=d.strftime("%Y-%m-%d"), lead_days=lead, run_utc=run.strftime("%Y-%m-%dT00:00"),
                             model=proto["forecast"]["model"], source_hash="tigge", grid_lat=points[s.site_id][0], grid_lon=points[s.site_id][1],
                             api_elevation_m=np.nan, **row))
    output.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(output.with_suffix(".errors.json"), json.dumps(errors, indent=2))
    write_text_atomic(output.with_suffix(".unavailable.json"), json.dumps(sorted(skipped), indent=2))
    if errors or not rows:
        if rows:
            pd.DataFrame(rows).to_csv(output.with_suffix(".partial.csv"), index=False)
        raise SystemExit(f"Incomplete retrieval ({len(errors)} site-days missing). Inspect {output.with_suffix('.errors.json')}; rerun to reuse the cache.")
    pd.DataFrame(rows).to_csv(output, index=False)
    return {"rows": len(rows), "unavailable_days": sorted(skipped)}


def fetch_seasons(proto: Protocol, sites_path, years: list[int], out_dir, cache, lead_days: int | None = None, key: str | None = None,
                  max_wait_min: float = 300, poll_s: float = 120, client=None) -> int:
    """All seasons in one pass: requests go into the ECMWF queue a few at a time, and each season's CSV is written once all are in.
    Returns the number of requests still waiting (0 when every season is written)."""
    lead = proto.lead_days_primary if lead_days is None else int(lead_days)
    if lead not in (proto.lead_days_primary, *proto.lead_days_secondary):
        raise ValueError(f"Lead {lead} days is not in the protocol")
    sites = validate_sites(pd.read_csv(sites_path))
    out_dir, cache = Path(out_dir), Path(cache)
    plans = {y: plan(proto, sites, f"{y}-01-01", f"{y}-12-31", lead) for y in years}
    result = collect([r for _, reqs in plans.values() for r in reqs], cache, key, max_wait_min, poll_s, client)
    if result["pending"]:
        print(f"{result['pending']} requests still waiting in the ECMWF queue. Run again later: finished work is kept.", flush=True)
        return result["pending"]
    files = list(result["files"].values())
    for y, (targets, _) in plans.items():
        info = build(proto, sites, targets, lead, files, result["unavailable"], out_dir / f"weather_{y}_lead{lead}.csv")
        print(f"{y}: {info['rows']} rows, {len(info['unavailable_days'])} days ECMWF cannot supply", flush=True)
    return 0


def fetch(proto: Protocol, sites_path, start, end, output, cache, lead_days: int | None = None, key: str | None = None, chunk_days: int = 31,
          max_wait_min: float = 300, client=None) -> None:
    """One date range into one CSV (same shape as the Open-Meteo fetch)."""
    lead = proto.lead_days_primary if lead_days is None else int(lead_days)
    sites = validate_sites(pd.read_csv(sites_path))
    targets, reqs = plan(proto, sites, start, end, lead, chunk_days)
    result = collect(reqs, Path(cache), key, max_wait_min, client=client)
    if result["pending"]:
        raise SystemExit(f"{result['pending']} requests still waiting in the ECMWF queue. Run again later: finished work is kept.")
    build(proto, sites, targets, lead, list(result["files"].values()), result["unavailable"], Path(output))
