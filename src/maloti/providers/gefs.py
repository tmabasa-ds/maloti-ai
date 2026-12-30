"""NOAA GEFSv12 forecasts: the 2000 to 2019 reforecast and the operational archive from 2021, both open on AWS without a login.

Both archives come from the same model version (GEFSv12, 0.25 degree files) and are read the same way: 00 UTC run, control plus
the first four perturbed members, steps 6 to 30 hours. Only the byte ranges of the wanted messages are downloaded, and only the
grid cells around the study region are kept. Winter 2020 is not covered: the reforecast stops in 2019 and the operational model
became version 12 in September 2020.

Stored per run date, member and grid cell, as whole numbers so files are small and exact to the stated unit:

    precip  mm water x 100, for the 6-hour periods ending at 6, 12, 18, 24 and 30 h
    temp    2 m temperature, K x 100, at 6, 12, 18, 24 and 30 h
    tmin    6-hour minimum 2 m temperature, K x 100, same periods
    hum     specific humidity, kg/kg x 1e6 (reforecast) or dewpoint, K x 100 (operational); `hum_kind` says which
    swe     snow water equivalent on the ground, mm x 100, at 3 and 30 h
    wind    10 m wind speed, m/s x 100, at 6, 12, 18, 24 and 30 h, control member only

GEFS has no snowfall field in the reforecast, so snowfall is derived later from precipitation and temperature, the same way for
both archives. A few files are absent at NOAA (three in the 2000 to 2024 winters). The run is then listed in `incomplete_runs`: its
target day is never scored, and the day's snow is carried forward from the members that do exist. NOAA data are open; NOAA asks for attribution and does not endorse this work.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

REFORECAST = "https://noaa-gefs-retrospective.s3.amazonaws.com/GEFSv12/reforecast"
OPERATIONAL = "https://noaa-gefs-pds.s3.amazonaws.com"
MEMBERS = ("c00", "p01", "p02", "p03", "p04")
STEPS = (6, 12, 18, 24, 30)
SWE_STEPS = (3, 30)
# Grid cells kept: 0.25 degree, north to south and west to east. Covers every site with a margin for interpolation.
LATS = np.round(np.arange(-28.25, -31.26, -0.25), 2)
LONS = np.round(np.arange(27.5, 29.76, 0.25), 2)
SHAPES = {"precip": 5, "temp": 5, "tmin": 5, "hum": 5, "swe": 2, "wind": 5}
# The same runs further out, for chances two to five days ahead (docs/LEAD_TIMES_DESIGN.md): `swe` is read on the target morning of each lead.
FAR_STEPS, FAR_SWE_STEPS = tuple(range(36, 127, 6)), (54, 78, 102, 126)
SCALE = {"precip": 100, "temp": 100, "tmin": 100, "swe": 100, "wind": 100}
USER_AGENT = "maloti-research"


def archive_for(year: int) -> str:
    if 2000 <= year <= 2019:
        return "reforecast"
    if year >= 2021:
        return "operational"
    raise ValueError(f"No GEFSv12 forecasts for the {year} winter")


def _get(url: str, first: int | None = None, last: int | None = None, attempts: int = 6) -> bytes:
    headers = {"User-Agent": USER_AGENT}
    if first is not None:
        headers["Range"] = f"bytes={first}-{'' if last is None else last}"
    for i in range(attempts):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                body = r.read()
            if first is not None and last is not None and len(body) != last - first + 1:
                raise OSError(f"short read from {url}")
            return body
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == attempts - 1:
                raise
        except OSError:
            if i == attempts - 1:
                raise
        time.sleep(2**i)
    raise AssertionError("unreachable")


def parse_index(text: str) -> list[tuple[int, int | None, str, str, str]]:
    """(first byte, last byte, variable, level, period) for each message of a .idx file."""
    rows = [line.split(":") for line in text.splitlines() if line.strip()]
    starts = [int(r[1]) for r in rows]
    return [(s, (starts[i + 1] - 1 if i + 1 < len(rows) else None), r[3], r[4], r[5]) for i, (s, r) in enumerate(zip(starts, rows, strict=True))]


def wanted(member: str, steps: tuple = STEPS, swe_steps: tuple = SWE_STEPS) -> dict[tuple[str, str, str], tuple[str, int]]:
    """{(variable, level, period): (our name, position)} for one member, in either archive."""
    out = {}
    for j, h in enumerate(steps):
        out["APCP", "surface", f"{h - 6}-{h} hour acc fcst"] = ("precip", j)
        out["TMP", "2 m above ground", f"{h} hour fcst"] = ("temp", j)
        out["TMIN", "2 m above ground", f"{h - 6}-{h} hour min fcst"] = ("tmin", j)
        out["SPFH", "2 m above ground", f"{h} hour fcst"] = ("hum", j)
        out["DPT", "2 m above ground", f"{h} hour fcst"] = ("hum", j)
        if member == "c00":
            out["UGRD", "10 m above ground", f"{h} hour fcst"] = ("u", j)
            out["VGRD", "10 m above ground", f"{h} hour fcst"] = ("v", j)
    for j, h in enumerate(swe_steps):
        out["WEASD", "surface", f"{h} hour fcst"] = ("swe", j)
    return out


def crop(message: bytes) -> np.ndarray:
    """The kept grid cells of one global 0.25 degree message."""
    import eccodes

    gid = eccodes.codes_new_from_message(message)
    try:
        geo = [eccodes.codes_get(gid, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees",
                                                   "iDirectionIncrementInDegrees", "jDirectionIncrementInDegrees", "jScansPositively")]
        if geo != [1440, 721, 90.0, 0.0, 0.25, 0.25, 0]:
            raise ValueError(f"Unexpected GEFS grid {geo}")
        values = eccodes.codes_get_values(gid).reshape(721, 1440)
    finally:
        eccodes.codes_release(gid)
    rows, cols = np.round((90 - LATS) * 4).astype(int), np.round(LONS * 4).astype(int)
    return values[np.ix_(rows, cols)]


def _files(archive: str, run: pd.Timestamp, member: str, hours: tuple = (3, *STEPS)) -> list[str]:
    day = f"{run:%Y%m%d}"
    if archive == "reforecast":
        names = ["apcp_sfc", "tmp_2m", "tmin_2m", "spfh_2m", "weasd_sfc"] + (["ugrd_hgt", "vgrd_hgt"] if member == "c00" else [])
        return [f"{REFORECAST}/{run:%Y}/{day}00/{member}/Days%3A1-10/{n}_{day}00_{member}.grib2" for n in names]
    name = "gec00" if member == "c00" else f"ge{member}"
    return [f"{OPERATIONAL}/gefs.{day}/00/atmos/pgrb2sp25/{name}.t00z.pgrb2s.0p25.f{h:03d}" for h in hours]


def sizes(far: bool) -> dict[str, int]:
    return {k: (len(FAR_SWE_STEPS) if k == "swe" else len(FAR_STEPS)) for k in SHAPES} if far else SHAPES


def fetch_member(run: pd.Timestamp, member: str, far: bool = False) -> dict[str, np.ndarray]:
    """One member of one run: {name: array[position, lat, lon]} in physical units. Any missing field is an error."""
    steps, swe_steps, n_of = (FAR_STEPS, FAR_SWE_STEPS, sizes(True)) if far else (STEPS, SWE_STEPS, SHAPES)
    want, found = wanted(member, steps, swe_steps), {}
    archive = archive_for(run.year)
    for url in _files(archive, run, member, steps if far else (3, *STEPS)):
        hits = [(first, last, want[var, level, period]) for first, last, var, level, period in parse_index(_get(url + ".idx").decode())
                if (var, level, period) in want]
        if archive == "reforecast":  # neighbouring small messages: one request for the span is quicker than many
            body = _get(url, hits[0][0], hits[-1][1]) if hits else b""
            parts = [(key, body[first - hits[0][0]: last - hits[0][0] + 1]) for first, last, key in hits]
        else:
            parts = [(key, _get(url, first, last)) for first, last, key in hits]
        for key, message in parts:
            found[key] = crop(message)
    out = {}
    for name, n in {**n_of, **({"u": n_of["wind"], "v": n_of["wind"]} if member == "c00" else {})}.items():
        if name == "wind":
            continue
        missing = [j for j in range(n) if (name, j) not in found]
        if missing:
            raise ValueError(f"{run:%Y-%m-%d} {member}: {name} missing at positions {missing}; no imputation")
        out[name] = np.stack([found[name, j] for j in range(n)])
    if member == "c00":
        out["wind"] = np.hypot(out.pop("u"), out.pop("v"))
    return out


def _pack(name: str, values: np.ndarray, hum_kind: str) -> np.ndarray:
    scale = SCALE.get(name) or (1e6 if hum_kind == "specific" else 100)
    whole = np.round(np.maximum(values, 0) * scale)
    if whole.max() > 65535:
        raise ValueError(f"{name} out of range for storage")
    return whole.astype(np.uint16)


def _member_job(args):
    """None when NOAA does not hold one of the files."""
    run, member, hum_kind, *far = args
    try:
        return {k: _pack(k, v, hum_kind) for k, v in fetch_member(run, member, *far).items()}
    except urllib.error.HTTPError as e:  # not picklable, so it must not leave the worker process
        if e.code == 404:
            print(f"absent at NOAA: {e.url}", flush=True)
            return None
        raise RuntimeError(f"HTTP {e.code} for {e.url}") from None


def fetch_season(year: int, months: tuple[int, int], out: Path, workers: int = 8, limit_days: int | None = None, far: bool = False) -> dict:
    """Every next-day forecast for target days in the season, one compressed file. Runs start the day before the first target day.
    `far` keeps hours 36 to 126 of the same runs in place of hours 6 to 30."""
    hum_kind = "specific" if archive_for(year) == "reforecast" else "dewpoint"
    last = pd.Timestamp(year, months[1], 1) + pd.offsets.MonthEnd(0)
    runs = list(pd.date_range(pd.Timestamp(year, months[0], 1), last) - pd.Timedelta(days=1))[:limit_days]
    jobs = [(r, m, hum_kind, far) for r in runs for m in MEMBERS]
    data = {k: np.zeros((len(runs), 1 if k == "wind" else len(MEMBERS), n, len(LATS), len(LONS)), np.uint16) for k, n in sizes(far).items()}
    absent = {}
    with ProcessPoolExecutor(workers) as ex:
        for i, got in enumerate(ex.map(_member_job, jobs)):
            r, m = divmod(i, len(MEMBERS))
            if got is None:
                absent.setdefault(r, []).append(m)
                continue
            for k, v in got.items():
                data[k][r, 0 if k == "wind" else m] = v
            if m == len(MEMBERS) - 1 and r % 10 == 0:
                print(f"{runs[r]:%Y-%m-%d} done", flush=True)
    for r, gone in absent.items():
        have = [m for m in range(len(MEMBERS)) if m not in gone]
        if not have:
            raise ValueError(f"No member at all for {runs[r]:%Y-%m-%d}")
        for k in SHAPES:
            if k != "wind":
                data[k][r, gone] = data[k][r, have].mean(axis=0).round()
    meta = dict(source=archive_for(year), incomplete_runs=[f"{runs[r]:%Y-%m-%d}" for r in sorted(absent)], hum_kind=hum_kind, members=MEMBERS,
                steps=FAR_STEPS if far else STEPS, swe_steps=FAR_SWE_STEPS if far else SWE_STEPS, lats=LATS.tolist(), lons=LONS.tolist(),
                runs=[f"{r:%Y-%m-%d}" for r in runs], licence="NOAA open data; attribution requested")
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), **data)
    return meta


def load_season(path: Path) -> tuple[dict, dict[str, np.ndarray]]:
    """(meta, {name: array[run, member, position, lat, lon]}) in physical units."""
    with np.load(path) as z:
        meta = json.loads(str(z["meta"]))
        hum = 1e6 if meta["hum_kind"] == "specific" else 100
        return meta, {k: z[k] / SCALE.get(k, hum) for k in SHAPES}


def season_of(path: Path) -> int:
    return int(re.search(r"(\d{4})", Path(path).stem).group(1))
