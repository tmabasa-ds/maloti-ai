"""Hours 36 to 78 of NOAA's runs, for the snow map two and three days ahead (docs/SNOW_MAP_DAYS_DESIGN.md).

    python scripts/data/gefs_near.py --year 2016 --out F/gefs_far_2016.npz

The same files and fields as gefs_season.py --far, which goes on to hour 126. Hours past 78 are left out to save time.
"""
from __future__ import annotations

import argparse
import time
import urllib.error
from pathlib import Path

import requests

from maloti.providers import gefs

gefs.FAR_STEPS, gefs.FAR_SWE_STEPS = tuple(range(36, 79, 6)), (54, 78)
_session = requests.Session()


def _get(url: str, first: int | None = None, last: int | None = None, attempts: int = 6) -> bytes:
    """gefs._get over one kept connection a worker, which saves a handshake for each of some fifty pieces a member."""
    headers = {"User-Agent": gefs.USER_AGENT} | ({} if first is None else {"Range": f"bytes={first}-{'' if last is None else last}"})
    for i in range(attempts):
        try:
            r = _session.get(url, headers=headers, timeout=60)
            if r.status_code == 404:
                raise urllib.error.HTTPError(url, 404, "absent", None, None)
            r.raise_for_status()
            if first is not None and last is not None and len(r.content) != last - first + 1:
                raise requests.ConnectionError(f"short read from {url}")
            return r.content
        except requests.RequestException:
            if i == attempts - 1:
                raise
        time.sleep(2**i)
    raise AssertionError("unreachable")


gefs._get = _get


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--limit-days", type=int)
    a = ap.parse_args(argv)
    meta = gefs.fetch_season(a.year, (5, 9), a.out, a.workers, a.limit_days, True)
    print(f"{len(meta['runs'])} runs -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
