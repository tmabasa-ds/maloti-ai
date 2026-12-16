"""Fetch the TIGGE development seasons (2016 to 2023 by default) on your own computer, resumably.

The dev-run workflow does the same fetch on GitHub Actions, but TIGGE comes off ECMWF tape through a shared queue, and a run that
waits longer than GitHub allows starts again from a cold cache. This script keeps everything on your disk instead:

- every request goes into the ECMWF Data Store queue once; job ids are kept in <cache>/tigge_jobs.json (the ledger),
- jobs already queued for your account (for example by an earlier Actions run) are adopted, not submitted again,
- finished files are downloaded once into <cache> and never fetched twice,
- days ECMWF cannot supply (May 2017 sits on a damaged tape) are retried day by day, then listed in
  weather/weather_<year>_lead1.unavailable.json, never imputed,
- stopping it (Ctrl+C, a closed laptop, a reboot) loses nothing: run the same command again and it carries on.

Output is exactly what `maloti fetch-tigge` writes and `maloti dev` reads: weather/weather_<year>_lead1.csv plus the
.unavailable.json and .errors.json beside it.

The ECMWF Data Store key is read from the ECMWF_DATASTORES_KEY environment variable, or else from ~/.ecmwfdatastoresrc
(a line `key: <your key>`; https://ecds.ecmwf.int/profile shows it). It is never printed, logged or written anywhere by this script.
Your account must have accepted the TIGGE licence (CC BY 4.0) on the dataset page.

    pip install -e ".[data]"
    python scripts/data/tigge_local.py                  # 2016 to 2023, waits until everything is in
    python scripts/data/tigge_local.py --status         # what is downloaded, queued and unavailable; contacts nobody
    python scripts/data/tigge_local.py --max-hours 2    # stop after two hours; rerun later to continue

Exit codes: 0 all seasons written, 3 requests still queued (rerun later), 2 no key found.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from maloti.protocol import load_protocol  # noqa: E402
from maloti.providers import tigge  # noqa: E402

DEFAULT_YEARS = list(range(2016, 2024))
RC_FILE = Path(os.environ.get("ECMWF_DATASTORES_RC_FILE", Path.home() / ".ecmwfdatastoresrc")).expanduser()


def key_source() -> str | None:
    """Where the key will come from, without reading it into anything that prints. None when there is no key."""
    if os.environ.get("ECMWF_DATASTORES_KEY", "").strip():
        return "the ECMWF_DATASTORES_KEY environment variable"
    if RC_FILE.exists():
        lines = RC_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
        if any(line.split(":", 1)[0].strip() == "key" and line.split(":", 1)[1].strip() for line in lines if ":" in line):
            return str(RC_FILE)
    return None


def sealed_years(proto) -> set[int]:
    return {int(s["test_year"]) for s in proto["splits"]["stages"]}


class _Lock:
    """One fetch per cache at a time, so two windows never submit the same request twice."""

    def __init__(self, path: Path):
        self.path = path

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            pid = int(self.path.read_text().strip() or 0)
            if pid and _alive(pid):
                raise SystemExit(f"Another fetch (process {pid}) is using {self.path.parent}. Let it finish or stop it first.")
        self.path.write_text(str(os.getpid()))
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def _alive(pid: int) -> bool:
    if pid == os.getpid():
        return False
    if os.name == "nt":
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def keep_awake(on: bool) -> None:
    """Ask Windows not to sleep while the fetch runs (the screen may still turn off). Elsewhere this does nothing."""
    if os.name == "nt":
        es_continuous, es_system_required = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | (es_system_required if on else 0))


def status(cache: Path, out_dir: Path, years: list[int]) -> dict:
    """Summary of the ledger and outputs on disk. Contacts nobody."""
    ledger = tigge.Ledger(cache / "tigge_jobs.json").jobs
    counts: dict[str, int] = {}
    for h, job in ledger.items():
        if (cache / f"tigge_{h}.grib").exists():
            state = "downloaded"
        else:
            state = job.get("state") or job.get("status") or ("submitted" if job.get("request_id") else "not submitted")
        counts[state] = counts.get(state, 0) + 1
    unavailable = sorted({str(d.date()) for job in ledger.values() if job.get("state") == "unavailable" for d in tigge._dates(job["request"])})
    written = {y: (out_dir / f"weather_{y}_lead1.csv").exists() for y in years}
    return {"requests": counts, "unavailable_days": unavailable, "seasons_written": written}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--years", type=int, nargs="+", default=DEFAULT_YEARS)
    p.add_argument("--sites", default=str(ROOT / "data" / "dev2024" / "maloti_sites.csv"))
    p.add_argument("--out-dir", default=str(ROOT / "weather"))
    p.add_argument("--cache", default=str(ROOT / "cache"), help="ledger and downloaded GRIB files; keep it between runs")
    p.add_argument("--lead-days", type=int, default=1)
    p.add_argument("--max-hours", type=float, default=72, help="stop waiting after this long; queued work is kept for the next run")
    p.add_argument("--poll-min", type=float, default=5, help="minutes between checks on the queue")
    p.add_argument("--status", action="store_true", help="show progress from the files on disk and exit")
    a = p.parse_args(argv)

    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    years, cache, out_dir = sorted(set(a.years)), Path(a.cache).resolve(), Path(a.out_dir).resolve()
    if sealed := sorted(set(years) & sealed_years(proto)):
        raise SystemExit(f"Refusing {sealed}: those are sealed test seasons and are never fetched here.")
    if a.status:
        print(json.dumps(status(cache, out_dir, years), indent=2))
        return 0

    source = key_source()
    if source is None:
        print("No ECMWF Data Store key found. Either set it for this window:\n"
              "    $env:ECMWF_DATASTORES_KEY = \"<your key>\"        (PowerShell)\n"
              "or create ~/.ecmwfdatastoresrc with the two lines\n"
              "    url: https://ecds.ecmwf.int/api\n"
              "    key: <your key>\n"
              "Your key is on https://ecds.ecmwf.int/profile once you are signed in.", file=sys.stderr)
        return 2
    print(f"{datetime.now(UTC):%Y-%m-%d %H:%M} UTC  seasons {years[0]}-{years[-1]}, lead {a.lead_days} day(s); key from {source}", flush=True)

    with _Lock(cache / "tigge_local.lock"):
        keep_awake(True)
        try:
            waiting = tigge.fetch_seasons(proto, a.sites, years, out_dir, cache, lead_days=a.lead_days, key=None,
                                          max_wait_min=a.max_hours * 60, poll_s=a.poll_min * 60)
        except KeyboardInterrupt:
            print("\nStopped. Everything finished so far is kept; run the same command again to carry on.", flush=True)
            return 3
        finally:
            keep_awake(False)

    s = status(cache, out_dir, years)
    print(json.dumps(s, indent=2), flush=True)
    if waiting:
        print(f"{waiting} requests are still in the ECMWF queue. Run the same command again later; nothing is submitted twice.")
        return 3
    print("All seasons written to", out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
