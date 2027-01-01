"""One record of what people in South Africa and Lesotho are told about the weather, as docs/TOLD_2027_DESIGN.md says. Standard library only.

    YR_CLIENT="name of the app, and a link or address" python scripts/told/record.py --store told

Each source stands alone: if one fails, the others are kept, the fault is written down, and the run ends with an error so that it is seen.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
YR = "https://api.met.no/weatherapi/locationforecast/2.0/complete"
YR_FROM_HOUR, HOURS = 12, 78
MAX_BYTES, MAX_WARNINGS = 5_000_000, 200
FEEDS = {"south-africa": ("http://caps.weathersa.co.za/Home/RssFeed", {"caps.weathersa.co.za", "www.weathersa.co.za"}),
         "lesotho": ("https://cap-sources.s3.amazonaws.com/ls-lms-en/rss.xml", {"cap-sources.s3.amazonaws.com"})}
PLAIN_CLIENT = "weather-record/1.0"


def get(url: str, client: str = PLAIN_CLIENT, tries: int = 3) -> bytes:
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": client, "Accept-Encoding": "gzip"}), timeout=60) as r:
                body = r.read(MAX_BYTES + 1)
                zipped = r.headers.get("Content-Encoding") == "gzip"
            if len(body) > MAX_BYTES:
                raise ValueError(f"{url}: too large")
            return gzip.decompress(body) if zipped else body
        except OSError as e:
            if k == tries - 1 or getattr(e, "code", 500) in (400, 401, 403, 404, 410):  # a refusal is not asked again
                raise
            time.sleep(5 * (k + 1))
    raise AssertionError


def periods(answer: dict, now: dt.datetime) -> dict:
    """The next 78 hours of one place: what a reader of Yr is shown, nothing else."""
    rows = []
    for t in answer["properties"]["timeseries"]:
        at = dt.datetime.fromisoformat(t["time"].replace("Z", "+00:00"))
        if at > now + dt.timedelta(hours=HOURS):
            break
        row = {"time": t["time"], "temp_c": t["data"]["instant"]["details"].get("air_temperature")}
        for n in (1, 6):
            p = t["data"].get(f"next_{n}_hours")
            if p:
                d = p.get("details", {})
                row[f"h{n}"] = [p["summary"]["symbol_code"], d.get("precipitation_amount"), d.get("probability_of_precipitation")]
        rows.append(row)
    if not rows:
        raise ValueError("Yr sent no hours")
    return {"updated_at": answer["properties"]["meta"]["updated_at"], "hours": rows}


def yr(store: Path, now: dt.datetime, client: str, sites: list[dict], fetch=get) -> str:
    out = store / "yr" / f"{now:%Y-%m-%d}.json.gz"
    if out.exists():
        return "already recorded"
    if now.hour < YR_FROM_HOUR:
        return "not yet, from 12 UTC"
    places = {}
    for s in sites:
        q = urllib.parse.urlencode({"lat": f"{float(s['latitude']):.4f}", "lon": f"{float(s['longitude']):.4f}", "altitude": round(float(s["elevation_m"]))})
        places[s["site_id"]] = periods(json.loads(fetch(f"{YR}?{q}", client)), now)
        time.sleep(0.2 if fetch is get else 0)
    out.parent.mkdir(parents=True, exist_ok=True)
    told = {"schema": "maloti.told-yr/1", "credit": "Data from MET Norway, CC BY 4.0, shortened", "recorded_at": now.isoformat(timespec="seconds"),
            "symbol_amount_mm_chance": "h1, h6", "sites": places}
    out.write_bytes(gzip.compress(json.dumps(told, separators=(",", ":")).encode(), mtime=0))
    return f"{len(places)} places"


def links(feed: bytes, hosts: set[str]) -> list[str]:
    """Addresses of the warnings in a feed, each once, only on the service's own machines."""
    found = dict.fromkeys((i.findtext("link") or "").strip() for i in ET.fromstring(feed).iter("item"))
    ok = [u for u in found if urllib.parse.urlsplit(u).scheme in ("http", "https") and urllib.parse.urlsplit(u).hostname in hosts]
    if len(ok) > MAX_WARNINGS:
        raise ValueError(f"{len(ok)} warnings in one feed")
    return ok


def warnings(store: Path, now: dt.datetime, name: str, fetch=get) -> str:
    url, hosts = FEEDS[name]
    folder = store / "warnings" / name
    (folder / "cap").mkdir(parents=True, exist_ok=True)
    feed = fetch(url)
    each = links(feed, hosts)
    (folder / f"feed-{now:%Y-%m-%d}.xml").write_bytes(feed)  # the last one of the day stays
    new, lost = 0, []
    for u in each:
        f = folder / "cap" / (re.sub(r"[^A-Za-z0-9._-]", "_", urllib.parse.urlsplit(u).path).strip("._")[-150:] or "warning")
        if f.exists():
            continue
        try:
            f.write_bytes(fetch(u))
            new += 1
        except (OSError, ValueError) as e:
            lost.append(f"{u}: {e}")
    with (folder / "seen.csv").open("a", encoding="utf-8", newline="") as s:
        csv.writer(s).writerow([now.isoformat(timespec="seconds"), len(each), new, len(lost)])
    if lost:
        raise ValueError(f"{len(lost)} of {len(each)} warnings could not be read, first {lost[0]}")
    return f"{len(each)} warnings in the feed, {new} new"


def record(store: Path, now: dt.datetime, client: str, fetch=get) -> bool:
    with (ROOT / "data" / "practice" / "sites.csv").open(encoding="utf-8") as f:
        sites = list(csv.DictReader(f))
    jobs = {n: (lambda n=n: warnings(store, now, n, fetch)) for n in FEEDS}
    jobs["yr"] = (lambda: yr(store, now, client, sites, fetch)) if client else (lambda: "left out: YR_CLIENT is not set")
    log, good = {"at": now.isoformat(timespec="seconds")}, True
    for name, job in jobs.items():
        try:
            log[name] = job()
        except Exception as e:  # noqa: BLE001  one source must never cost us another
            good, log[name] = False, f"FAILED {type(e).__name__}: {e}"[:400]
        print(f"{name}: {log[name]}")
    with (store / "log.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(log) + "\n")
    return good


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--store", type=Path, required=True)
    a = ap.parse_args()
    a.store.mkdir(parents=True, exist_ok=True)
    return 0 if record(a.store, dt.datetime.now(dt.UTC), os.environ.get("YR_CLIENT", "").strip()) else 1


if __name__ == "__main__":
    sys.exit(main())
