"""The air above the mountains: temperature, height, moisture and wind at 850, 700 and 500 hPa, from NOAA's GEFSv12 control run and ECMWF's main forecast.
Open archives, no login. Only the 16 points around the sites are kept, one degree apart: [run, field, level, step, lat, lon].

NOAA: AWS `noaa-gefs-retrospective` to 2019 and `noaa-gefs-pds` after. No height at 850 hPa is kept (NaN); `snowfall3` works it out.
ECMWF: WeatherBench 2 to 2022 (1.5 degree averages), ECMWF open data from 2023 (0.4 then 0.25 degree, averaged here over about 1.5 degrees).
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import ai_weather as aw
from maloti.providers import gefs

LATS, LONS = np.arange(-28.0, -31.5, -1), np.arange(27.0, 30.5, 1)
FIELDS, LEVELS = ("t", "z", "q", "u", "v"), (850, 700, 500)
SCALE = {"t": 0.01, "z": 1.0, "q": 1e-6, "u": 0.01, "v": 0.01}  # stored as whole numbers of these
GAP = -32768
WB2 = f"{aw.WB2}/hres/2016-2022-0012-240x121_equiangular_with_poles_conservative.zarr"
WB2_NAMES = ("temperature", "geopotential", "specific_humidity", "u_component_of_wind", "v_component_of_wind")
WB2_LEVELS = (50, 100, 150, 200, 250, 300, 400, 500, 600, 700, 850, 925, 1000)


def specific_humidity(t_k: np.ndarray, rh: np.ndarray, level: float) -> np.ndarray:
    t = t_k - 273.15
    e = rh / 100 * 6.112 * np.exp(17.625 * t / (243.04 + t))
    return 0.622 * e / (level - 0.378 * e)


def at_points(f: np.ndarray, first_lat: float, step_lat: float, first_lon: float, step_lon: float) -> np.ndarray:
    """Straight-line reading of a [..., lat, lon] field at the 16 points."""
    y, x = (LATS - first_lat) / step_lat, ((LONS - first_lon) % 360) / step_lon
    i, j = np.floor(y + 1e-9).astype(int), np.floor(x + 1e-9).astype(int)
    fy, fx = (y - i)[:, None], (x - j)[None]
    g = lambda a, b: f[..., np.minimum(i + a, f.shape[-2] - 1)[:, None], ((j + b) % f.shape[-1])[None]]  # noqa: E731
    return (1 - fy) * ((1 - fx) * g(0, 0) + fx * g(0, 1)) + fy * ((1 - fx) * g(1, 0) + fx * g(1, 1))


def message_at_points(message: bytes, smooth: bool) -> np.ndarray:
    """`smooth`: ECMWF's fine grid, averaged over about 1.5 degrees first. An even number of cells is centred half a cell up and to the left."""
    import eccodes

    gid = eccodes.codes_new_from_message(message)
    try:
        nx, ny, lat, lon = (eccodes.codes_get(gid, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "longitudeOfFirstGridPointInDegrees"))
        if lat != 90 or eccodes.codes_get(gid, "jScansPositively"):
            raise ValueError("Unexpected grid")
        v = eccodes.codes_get_values(gid).reshape(ny, nx)
    finally:
        eccodes.codes_release(gid)
    d, half = 360 / nx, 0.0
    if smooth:
        from scipy.ndimage import uniform_filter

        v, half = uniform_filter(v, {1440: 6, 900: 4}[nx], mode="wrap"), d / 2
    return at_points(v, 90 + half, -d, lon - half, d)


def noaa(run: pd.Timestamp, hour: int = 0, steps: tuple = gefs.STEPS) -> np.ndarray:
    """`hour` and `steps` other than these only for runs since 2020."""
    out, day = np.full((5, 3, len(steps), len(LATS), len(LONS)), np.nan), f"{run:%Y%m%d}"
    names = (("TMP", "tmp"), ("HGT", "hgt"), ("SPFH", "spfh"), ("UGRD", "ugrd"), ("VGRD", "vgrd"))
    kept = [(a, b) for a in range(5) for b in range(3) if (a, b) != (1, 0)]
    if run.year < 2020:
        for a, b in kept:
            part = "abv700mb_" if LEVELS[b] <= 700 else ""
            url = f"{gefs.REFORECAST}/{run:%Y}/{day}00/c00/Days%3A1-10/{names[a][1]}_pres_{part}{day}00_c00.grib2"
            want = {(names[a][0], f"{LEVELS[b]} mb", f"{h} hour fcst"): j for j, h in enumerate(gefs.STEPS)}
            for first, last, v, level, when in gefs.parse_index(gefs._get(url + ".idx").decode()):
                if (v, level, when) in want:
                    out[a, b, want[v, level, when]] = message_at_points(gefs._get(url, first, last), False)
    else:
        for j, h in enumerate(steps):
            url = f"{gefs.OPERATIONAL}/gefs.{day}/{hour:02d}/atmos/pgrb2ap5/gec00.t{hour:02d}z.pgrb2a.0p50.f{h:03d}"
            want = {("RH" if names[a][0] == "SPFH" else names[a][0], f"{LEVELS[b]} mb", f"{h} hour fcst"): (a, b) for a, b in kept}
            for first, last, v, level, when in gefs.parse_index(gefs._get(url + ".idx").decode()):
                if (v, level, when) in want:
                    a, b = want[v, level, when]
                    out[a, b, j] = message_at_points(gefs._get(url, first, last), False)
        for b, level in enumerate(LEVELS):
            out[2, b] = specific_humidity(out[0, b], out[2, b], level)
    if np.isnan(out[[0, 2, 3, 4]]).any() or np.isnan(out[1, 1:]).any():
        raise ValueError(f"{day}: a field is missing")
    return out


def ecmwf(run: pd.Timestamp, hour: int = 0, steps: tuple = gefs.STEPS) -> np.ndarray:
    """`hour` and `steps` other than these only for runs of the live winter."""
    if run.year <= 2022:
        from numcodecs import Blosc

        at, out = int((run - pd.Timestamp("2016-01-01")) / pd.Timedelta(hours=12)), []
        rows = [WB2_LEVELS.index(k) for k in LEVELS]
        for name in WB2_NAMES:  # one file holds steps 0 to 42 hours, all levels, the whole globe, south to north
            a = np.frombuffer(Blosc().decode(gefs._get(f"{WB2}/{name}/{at}.0.0.0.0")), "<f4").reshape(8, 13, 240, 121)
            out.append(at_points(a[1:6][:, rows].transpose(1, 0, 3, 2), -90, 1.5, 0, 1.5) / (9.80665 if name == "geopotential" else 1))
        return np.stack(out)
    early, day = run < pd.Timestamp("2023-07-12"), f"{run:%Y%m%d}"
    base, folder, out = aw.ECMWF_EARLY if early else aw.ECMWF, "0p4-beta" if run.year == 2023 else "ifs/0p25", np.zeros((5, 3, len(steps), len(LATS), len(LONS)))
    for j, h in enumerate(steps):
        url = f"{base}/{day}/{hour:02d}z/{folder}/oper/{day}{hour:02d}0000-{h}h-oper-fc"
        rows = {(r["param"], int(r["levelist"])): r for r in map(json.loads, aw._busy_get(url + ".index").decode().splitlines()) if r["levtype"] == "pl"}
        whole = aw._busy_get(url + ".grib2") if early else None  # Amazon's copy refuses most requests, so one large one
        for a, p in enumerate(("t", "gh", "q", "u", "v")):
            for b, level in enumerate(LEVELS):
                r = rows[p, level]
                first, last = r["_offset"], r["_offset"] + r["_length"] - 1
                out[a, b, j] = message_at_points(whole[first:last + 1] if early else aw._busy_get(url + ".grib2", first, last), True)
    return out


def pack(v: np.ndarray) -> np.ndarray:
    s = np.array([SCALE[f] for f in FIELDS])[None, :, None, None, None, None]
    return np.where(np.isnan(v), GAP, np.round(np.nan_to_num(v) / s)).astype("int16")


def unpack(v: np.ndarray) -> np.ndarray:
    s = np.array([SCALE[f] for f in FIELDS])[None, :, None, None, None, None]
    return np.where(v == GAP, np.nan, v * s)


def runs_of(winter: int) -> pd.DatetimeIndex:
    return pd.date_range(f"{winter}-04-30", f"{winter}-09-29")


def fetch(source: str, winter: int, workers: int = 16) -> np.ndarray:
    """A whole winter. A run that is not in the archive (404) is left as a gap."""
    def one(run):
        try:
            return {"noaa": noaa, "ecmwf": ecmwf}[source](run)
        except OSError as e:
            if getattr(e, "code", None) != 404:
                raise
            return np.full((5, 3, 5, len(LATS), len(LONS)), np.nan)

    with ThreadPoolExecutor(workers) as ex:
        return np.stack(list(ex.map(one, runs_of(winter))))


def load(path: Path, winter: int) -> np.ndarray:
    with np.load(path, allow_pickle=False) as z:
        return unpack(z[f"w{winter}"])
