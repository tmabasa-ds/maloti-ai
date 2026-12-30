"""Published past forecasts from AI weather models and the physics models they are compared with, all open without a login.

    graphcast_gfs  Google DeepMind's GraphCast (operational version), started by NOAA/CIRA from NOAA's own analysis. 2022 onwards.
    graphcast_ifs  the same model started from ECMWF's analysis. 2022 onwards.
    gfs            NOAA's GFS, the physics model that starts from the same analysis as graphcast_gfs.
    aifs           ECMWF's AIFS (version 0.2.1 in winter 2024), from ECMWF open data.
    ifs            ECMWF's main physics forecast. 2016 to 2022 from WeatherBench 2, 2023 (0.4 degree) and 2024 from ECMWF open data.
    ens            the first five members of ECMWF's physics ensemble, same places, from 2018. WeatherBench 2 also has a store for 2016 to
                   2024, but about one file in six is missing from it, so it is not used.

Every one but `ens` is a single forecast. All are kept at 0.25 degree, 00 UTC run, steps 6 to 30 hours, cropped to the grid cells `gefs` keeps. Files hold, per run:
precip (mm in each 6 hours), temp (2 m, K), wind (10 m, m/s; not for ECMWF in 2023), and moisture as `dew` (2 m dewpoint, K) or, for GraphCast, which has no
moisture near the ground, `q` (specific humidity at `LEVELS`). `ifs` and `ens` have no moisture here.
"""
from __future__ import annotations

import io
import json
import random
import re
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import gefs

MLWP = "https://noaa-oar-mlwp-data.s3.amazonaws.com"
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
ECMWF, ECMWF_EARLY = "https://storage.googleapis.com/ecmwf-open-data", "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"  # Google holds 12 July 2023 onwards
GRAPHCAST = {"graphcast_gfs": "GRAP_v100_GFS", "graphcast_ifs": "GRAP_v100_IFS"}
SOURCES = {**{s: (2022, 2023, 2024) for s in (*GRAPHCAST, "gfs")}, "aifs": (2024,), "ifs": (2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024), "ens": (2018, 2019, 2021, 2022, 2023, 2024)}
WB2 = "https://storage.googleapis.com/weatherbench2/datasets"
ENS, ENS_MEMBERS = f"{WB2}/ifs_ens/2018-2022-1440x721.zarr", 5
HRES = f"{WB2}/hres/2016-2022-0012-1440x721.zarr"
LEVELS = (600, 700, 850, 925)
UNITS = {"m": 1000, "kg m**-2": 1, "mm": 1, "K": 1, "m s**-1": 1}
ROWS, COLS = np.round((90 - gefs.LATS) * 4).astype(int), np.round(gefs.LONS * 4).astype(int)
STEPS = gefs.STEPS


def allowed(year: int, source: str) -> None:
    if year >= 2025 or year not in SOURCES[source]:
        raise ValueError(f"{source} {year} is a sealed test season, later, or not covered")


def unshuffle(body: bytes, shape: tuple[int, ...]) -> np.ndarray:
    """One netCDF chunk of 4-byte floats: zlib, then the byte shuffle."""
    raw = np.frombuffer(zlib.decompress(body), np.uint8)
    return raw.reshape(4, -1).T.copy().view("<f4").reshape(shape)


def crop(field: np.ndarray) -> np.ndarray:
    return field[..., ROWS[:, None], COLS[None, :]]


def references(source: str, name: str) -> tuple[int, int, pd.DataFrame]:
    """(runs, steps, byte ranges of one variable in order [run, step])."""
    import pyarrow.parquet as pq

    base = f"{MLWP}/parquet/{GRAPHCAST[source]}_combined_all.parq"
    meta = json.loads(gefs._get(f"{base}/.zmetadata"))
    n, steps = meta["metadata"][f"{name}/.zarray"]["shape"][:2]
    size, parts = meta["record_size"], []
    for k in range(-(-n * steps // size)):
        parts.append(pq.read_table(io.BytesIO(gefs._get(f"{base}/{name}/refs.{k}.parq"))).to_pandas())
    return n, steps, pd.concat(parts, ignore_index=True)


def _graphcast_job(job):
    name, url, first, size = job
    body = gefs._get(url, first, first + size - 1)
    if name != "q":
        return crop(unshuffle(body, (721, 1440)))
    return crop(unshuffle(body, (13, 721, 1440)))


class Remote(io.RawIOBase):
    """A file on the web, read in 1 MB pieces, so that h5py can open it without downloading it."""
    PIECE = 1 << 20

    def __init__(self, url: str):
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": gefs.USER_AGENT}), timeout=60) as r:
            self.size = int(r.headers["Content-Length"])
        self.url, self.at, self.held = url, 0, {}

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, whence=0):
        self.at = to + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, into):
        first, last = self.at, min(self.at + len(into), self.size) - 1
        if last < first:
            return 0
        if last - first >= self.PIECE:
            body = gefs._get(self.url, first, last)
        else:
            body = b""
            for k in range(first // self.PIECE, last // self.PIECE + 1):
                if k not in self.held:
                    self.held[k] = gefs._get(self.url, k * self.PIECE, min((k + 1) * self.PIECE, self.size) - 1)
                body += self.held[k]
            skip = first % self.PIECE
            body = body[skip:skip + last - first + 1]
        into[:len(body)] = body
        self.at += len(body)
        return len(body)


def _whole_file_job(args) -> dict | None:
    """One GraphCast run straight from its file, for runs the archive's index leaves out. None if there is no such file."""
    import h5py

    source, run, names = args
    url = f"{MLWP}/{GRAPHCAST[source]}/{run:%Y}/{run:%m%d}/{GRAPHCAST[source]}_{run:%Y%m%d}00_f000_f240_06.nc"
    try:
        remote = Remote(url)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise RuntimeError(f"HTTP {e.code} for {url}") from None
    with h5py.File(remote, "r") as f:
        if f["latitude"][0] != 90 or f["longitude"][0] != 0:
            raise ValueError(f"Unexpected grid in {url}")
        out = {}
        for n in names:
            v, scale, add = f[n], *(float(np.ravel(f[n].attrs.get(k, d))[0]) for k, d in (("scale_factor", 1), ("add_offset", 0)))
            out[n] = np.stack([crop(v[h // 6]) for h in STEPS]) * scale + add
        return out


def fetch_graphcast(source: str, year: int, runs: pd.DatetimeIndex, workers: int) -> tuple[dict, list]:
    levels = [1000, 925, 850, 700, 600, 500, 400, 300, 250, 200, 150, 100, 50]
    out, absent = {}, set()
    names = ("apcp", "t2", "u10", "v10", *(("q",) if source == "graphcast_gfs" else ()))  # moisture is 38 MB a step, so only where it is used
    for name in names:
        _, steps, ref = references(source, name)
        ref = ref.assign(step=np.arange(len(ref)) % steps)
        # The folder holds at least one file made from the other start, so the name of the file decides, not the folder.
        ref["run"] = ref.path.map(lambda p: m[1] if (m := re.search(rf"/{GRAPHCAST[source]}_(\d{{10}})_f000", str(p))) else None)
        ref = ref.dropna(subset="run").set_index(["run", "step"])
        jobs, where = [], []
        for i, r in enumerate(runs):
            for j, h in enumerate(STEPS):
                key = (f"{r:%Y%m%d}00", h // 6)
                if key not in ref.index or not int(ref.loc[key, "size"]):
                    absent.add(i)
                    continue
                q = ref.loc[key]
                jobs.append((name, q["path"].replace("s3://noaa-oar-mlwp-data", MLWP), int(q["offset"]), int(q["size"])))
                where.append((i, j))
        got = np.full((len(runs), 5, *((13,) if name == "q" else ()), len(gefs.LATS), len(gefs.LONS)), np.nan, "float32")
        with ProcessPoolExecutor(workers) as ex:
            for (i, j), v in zip(where, ex.map(_graphcast_job, jobs, chunksize=4), strict=True):
                got[i, j] = v
        out[name] = got
        print(source, year, name, "done", flush=True)
    again = sorted(absent)
    with ProcessPoolExecutor(min(workers, 6)) as ex:
        for i, got in zip(again, ex.map(_whole_file_job, [(source, runs[i], names) for i in again]), strict=True):
            if got is not None:
                absent.discard(i)
                for n in names:
                    out[n][i] = got[n]
    q = {"q": out["q"][:, :, [levels.index(v) for v in LEVELS]]} if "q" in out else {}
    return {"precip": out["apcp"] * 1000, "temp": out["t2"], "wind": np.hypot(out["u10"], out["v10"]), **q}, sorted(absent)


def _message(url: str, rows: dict) -> dict:
    return {k: gefs.crop(gefs._get(url, a, b)) for k, (a, b) in rows.items()}


def _finish(f: dict) -> dict:
    if "u" in f:
        f["wind"] = np.hypot(f.pop("u"), f.pop("v"))
    return f


def _gfs_job(run: pd.Timestamp):
    out = {}
    for j, h in enumerate(STEPS):
        url = f"{GFS}/gfs.{run:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.0p25.f{h:03d}"
        want = {("APCP", "surface", f"{h - 6}-{h} hour acc fcst"): "precip", ("TMP", "2 m above ground", f"{h} hour fcst"): "temp", ("DPT", "2 m above ground", f"{h} hour fcst"): "dew",
                ("UGRD", "10 m above ground", f"{h} hour fcst"): "u", ("VGRD", "10 m above ground", f"{h} hour fcst"): "v"}
        rows = {}
        for a, b, *key in gefs.parse_index(gefs._get(url + ".idx").decode()):
            if tuple(key) in want:
                rows.setdefault(want[tuple(key)], (a, b))
        if len(rows) != 5:
            raise ValueError(f"{url}: found only {sorted(rows)}")
        out[j] = _finish(_message(url, rows))
    return {k: np.stack([out[j][k] for j in range(5)]) for k in out[0]}


def _ecmwf_crop(message: bytes) -> np.ndarray:
    """ECMWF open data start at 180 W. In 2023 they came every 0.4 degrees, so those are interpolated to the kept grid."""
    import eccodes

    gid = eccodes.codes_new_from_message(message)
    try:
        get = lambda k: eccodes.codes_get(gid, k)  # noqa: E731
        nx, ny, lon = get("Ni"), get("Nj"), get("longitudeOfFirstGridPointInDegrees")
        if (nx, ny) not in ((1440, 721), (900, 451)) or get("latitudeOfFirstGridPointInDegrees") != 90 or get("jScansPositively"):
            raise ValueError("Unexpected ECMWF grid")
        values, units = eccodes.codes_get_values(gid).reshape(ny, nx), get("units")
    finally:
        eccodes.codes_release(gid)
    y, x = (90 - gefs.LATS) * nx / 360, ((gefs.LONS - lon) % 360) * nx / 360
    i, j = np.floor(y + 1e-9).astype(int), np.floor(x + 1e-9).astype(int)
    fy, fx = np.clip(y - i, 0, 1)[:, None], np.clip(x - j, 0, 1)[None, :]
    got = lambda a, b: values[np.ix_(i + a, j + b)]  # noqa: E731
    field = (1 - fy) * ((1 - fx) * got(0, 0) + fx * got(0, 1)) + fy * ((1 - fx) * got(1, 0) + fx * got(1, 1))
    if units not in UNITS:  # cycle 50r2 (2027) changes rain from m to kg m**-2; anything else must stop the run
        raise ValueError(f"Unknown unit {units!r} from ECMWF")
    return field * UNITS[units]


def _busy_get(url: str, first: int | None = None, last: int | None = None) -> bytes:
    """ECMWF's Amazon copy answers most requests with "slow down". Wait a little and ask again, for as long as it takes."""
    for _ in range(80):
        try:
            return gefs._get(url, first, last, attempts=1)
        except urllib.error.HTTPError as e:
            if e.code != 503:
                raise
        except OSError:
            pass
        time.sleep(random.uniform(1, 3))
    raise OSError(f"still busy: {url}")


def _ecmwf_job(args):
    """One run from ECMWF open data: (source, day) or (source, day, hour of the run, steps). `ens` is the first members of the ensemble, [member, step, lat, lon]."""
    source, run, hour, steps = args if len(args) == 4 else (*args, 0, STEPS)
    early = run < pd.Timestamp("2023-07-12")  # there, only what is scored: no wind
    names = {"tp": "total", "2t": "temp", **({} if run.year == 2023 else {"10u": "u", "10v": "v"}), **({"2d": "dew"} if source == "aifs" else {})}
    folder = "0p4-beta" if run.year == 2023 else f"{'aifs' if source == 'aifs' else 'ifs'}/0p25"
    kind, tail = ("enfo", "enfo-ef") if source == "ens" else ("oper", "oper-fc")
    members = [str(m + 1) for m in range(ENS_MEMBERS)] if source == "ens" else [None]
    got = []
    for h in steps:
        url = f"{ECMWF_EARLY if early else ECMWF}/{run:%Y%m%d}/{hour:02d}z/{folder}/{kind}/{run:%Y%m%d}{hour:02d}0000-{h}h-{tail}"
        index = [json.loads(line) for line in _busy_get(url + ".index").decode().splitlines()]
        rows = {(r.get("number"), names[r["param"]]): r for r in index if r["levtype"] == "sfc" and r["param"] in names}
        step = []
        for m in members:
            if any((m, k) not in rows for k in names.values()):
                raise ValueError(f"{url}: a field is missing")
            step.append(_finish({k: _ecmwf_crop(_busy_get(url + ".grib2", rows[m, k]["_offset"], rows[m, k]["_offset"] + rows[m, k]["_length"] - 1)) for k in names.values()}))
        got.append({k: np.stack([s[k] for s in step]) for k in step[0]})
    out = {k: np.stack([g[k] for g in got], axis=1) for k in got[0]}
    out["precip"] = np.diff(out.pop("total"), axis=1, prepend=0)  # counted from the start of the run
    return out if source == "ens" else {k: v[0] for k, v in out.items()}


def blosc_part(url: str, first: int, count: int) -> np.ndarray:
    """`count` 4-byte floats from position `first` of a blosc-packed chunk, reading only the blocks that hold them."""
    from numcodecs import blosc

    head = gefs._get(url, 0, 4095)
    size, block = (int.from_bytes(head[a:a + 4], "little") for a in (4, 8))
    if head[2] & 2:  # stored as is
        return np.frombuffer(gefs._get(url, 16 + first * 4, 15 + (first + count) * 4), "<f4")
    blocks = -(-size // block)
    if 16 + 4 * blocks > len(head):
        head = gefs._get(url, 0, 15 + 4 * blocks)
    starts = np.frombuffer(head[16:16 + 4 * blocks], "<i4")
    order = sorted(int(s) for s in starts)
    ends = dict(zip(order, [*order[1:], int.from_bytes(head[12:16], "little")], strict=True))
    lo, hi = first * 4 // block, ((first + count) * 4 - 1) // block
    parts = []
    for b in range(lo, hi + 1):
        body, n = gefs._get(url, int(starts[b]), ends[int(starts[b])] - 1), min(block, size - b * block)
        kind = bytes([*head[:2], head[2] | (16 if n < block else 0), head[3]])  # a short last block is never split into byte streams
        parts.append(blosc.decompress(kind + n.to_bytes(4, "little") + n.to_bytes(4, "little") + (20 + len(body)).to_bytes(4, "little") + (20).to_bytes(4, "little") + body))
    return np.frombuffer(b"".join(parts), "<f4")[first - lo * block // 4:][:count]


def _wb2_job(job) -> np.ndarray:
    """[member, lat, lon] of one variable at one step, or [1, lat, lon] for a single forecast."""
    url, members, lats_up = job
    rows = 720 - ROWS if lats_up else ROWS
    top, n = int(rows.min()), len(ROWS)
    return np.stack([blosc_part(url, (m * 721 + top) * 1440, n * 1440).reshape(n, 1440)[rows - top][:, COLS] for m in range(members)])


def fetch_wb2(source: str, runs: pd.DatetimeIndex, workers: int, steps: tuple = STEPS) -> dict:
    """ECMWF's physics forecasts from WeatherBench 2: every chunk must be there, a hole is an error."""
    from numcodecs import Blosc

    store, start = (ENS, "2018-01-01") if source == "ens" else (HRES, "2016-01-01")
    lat = np.frombuffer(Blosc().decode(gefs._get(f"{store}/latitude/0")), "<f4")
    members, middle = (ENS_MEMBERS, "0.") if source == "ens" else (1, "")
    when = ((runs - pd.Timestamp(start)) / pd.Timedelta(hours=12)).astype(int)
    out = {}
    for ours, name in {"precip": "total_precipitation", "temp": "2m_temperature", "wind": "10m_wind_speed"}.items():
        jobs = [(f"{store}/{name}/{t}.{middle}{h // 6}.0.0", members, bool(lat[0] < 0)) for t in when for h in steps]
        with ProcessPoolExecutor(workers) as ex:
            got = np.stack(list(ex.map(_wb2_job, jobs, chunksize=4))).reshape(len(runs), len(steps), members, len(gefs.LATS), len(gefs.LONS))
        out[ours] = got.transpose(0, 2, 1, 3, 4)
    out["precip"] = np.diff(out["precip"], axis=2, prepend=0) * 1000
    return out if source == "ens" else {k: v[:, 0] for k, v in out.items()}


def _try(args):
    source, run = args
    try:
        return _gfs_job(run) if source == "gfs" else _ecmwf_job(args)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise RuntimeError(f"HTTP {e.code} for {e.url}") from None


def fetch(source: str, year: int, out: Path, workers: int, days: int | None = None) -> dict:
    allowed(year, source)
    runs = pd.date_range(f"{year}-04-30", f"{year}-09-29")[:days]
    if source in GRAPHCAST:
        data, absent = fetch_graphcast(source, year, runs, workers)
    elif source in ("ifs", "ens") and year <= 2022:
        data, absent = fetch_wb2(source, runs, workers), []
    else:
        with ProcessPoolExecutor(workers) as ex:
            got = list(ex.map(_try, [(source, r) for r in runs]))
        absent = [i for i, g in enumerate(got) if g is None]
        blank = {k: np.full_like(v, np.nan) for k, v in next(g for g in got if g is not None).items()}
        data = {k: np.stack([(g or blank)[k] for g in got]).astype("float32") for k in blank}
    meta = {"source": source, "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": [f"{runs[i]:%Y-%m-%d}" for i in absent], "levels": LEVELS}
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, meta=json.dumps(meta), **data)
    print(source, year, len(runs), "runs, absent", meta["absent"],
          {k: [round(float(np.nanmin(v)), 5), round(float(np.nanmean(v)), 5), round(float(np.nanmax(v)), 5)] for k, v in data.items()}, flush=True)
    return meta
