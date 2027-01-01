"""Chances for any place in the range, not only the 97 sites (docs/SNOW_MAP_DESIGN.md).

Nothing is taught here. A place gets the same inputs as a site: what VIIRS measured inside its own 3 km circle, the forecasts at its own height,
and its own terrain. Where the model listens to other sites, a place listens to the 97 sites, as they are what the model learned to listen to.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from maloti import ecmwf_rival, live, mountain, round3, round8, snowfall2
from maloti.round4 import KEY
from maloti.schemas import ContractError

BOX = {"south": -30.9, "north": -28.4, "west": 27.5, "east": 29.7}
STEP_DEG = 0.025
# 500 m cells in UTM zone 35 south that cover the box
CELL_M, EAST0, NORTH0, NX, NY = 500, 547_000, 6_859_000, 436, 564
RADIUS_M = 3000.0
OWN_KM = 5.0  # a site this near is the place itself. No two sites are nearer than 6 km
QUANTILES, SHARES = (5, 25, 50, 75, 95), (0.0, 0.1, 0.2, 0.4, 0.6)
BANDS = ("r1", "r2", "r3", "t4", "t5")
FIRST_FILL = 65527


def lattice() -> pd.DataFrame:
    lats = np.round(np.arange(BOX["north"], BOX["south"] - 1e-9, -STEP_DEG), 3)
    lons = np.round(np.arange(BOX["west"], BOX["east"] + 1e-9, STEP_DEG), 3)
    la, lo = (v.ravel() for v in np.meshgrid(lats, lons, indexing="ij"))
    return pd.DataFrame({"site_id": [f"P{i:05d}" for i in range(len(la))], "latitude": la, "longitude": lo})


def km(a: pd.DataFrame, b: pd.DataFrame) -> np.ndarray:
    """Great circle distance [a, b]."""
    la, lo = np.radians(a.latitude.to_numpy())[:, None], np.radians(a.longitude.to_numpy())[:, None]
    lb, lp = np.radians(b.latitude.to_numpy())[None], np.radians(b.longitude.to_numpy())[None]
    h = np.sin((lb - la) / 2) ** 2 + np.cos(la) * np.cos(lb) * np.sin((lp - lo) / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(h))


def near(lat: np.ndarray, lon: np.ndarray, places: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(place row, pixel) for every pixel inside a place's 3 km circle, as scripts/data/viirs_raw.py draws it."""
    la, lo, mid = places.latitude.to_numpy(), places.longitude.to_numpy(), np.cos(np.radians(places.latitude.mean()))
    flat = lambda a, b: np.column_stack([a * 111_200, b * 111_320 * mid])  # noqa: E731
    lists = cKDTree(flat(lat, lon)).query_ball_point(flat(la, lo), RADIUS_M * 1.06)
    n = np.array([len(x) for x in lists])
    p, i = np.repeat(np.arange(len(places)), n), np.concatenate([np.asarray(x, dtype=int) for x in lists]) if n.sum() else np.array([], int)
    inside = np.hypot((lat[i] - la[p]) * 111_200, (lon[i] - lo[p]) * 111_320 * np.cos(np.radians(la[p]))) <= RADIUS_M
    return p[inside], i[inside]


def describe(lat: np.ndarray, lon: np.ndarray, sat: np.ndarray, v: dict[str, np.ndarray], places: pd.DataFrame) -> pd.DataFrame:
    """scripts/data/viirs_raw.py `describe`, for thousands of places at once."""
    m = len(places)
    p, i = near(lat.astype(float), lon.astype(float), places)
    w = {b: v[b][i] for b in BANDS}
    count = lambda k: np.bincount(p[k], minlength=m).astype(float)  # noqa: E731
    with np.errstate(invalid="ignore", divide="ignore"):
        def stats(x, k, name):
            n, x, q = count(k), x[k], p[k]
            mean = np.bincount(q, x, m) / n
            return n, {f"{name}_mean": mean, f"{name}_std": np.sqrt(np.bincount(q, (x - mean[q]) ** 2, m) / n)}
        total, seen = np.bincount(p, minlength=m), np.isfinite(w["r1"]) & np.isfinite(w["r3"])
        ok = seen & (w["r1"] + w["r3"] > 0)
        x = (w["r1"] - w["r3"]) / (w["r1"] + w["r3"])
        n, nd = stats(x, ok, "nd")
        out = {"n": total, "has": n / total, **nd}
        order = np.lexsort((x[ok], p[ok]))
        xs, start = x[ok][order], np.concatenate([[0], np.cumsum(n)[:-1]]).astype(int)
        some = n > 0
        for q in QUANTILES:
            at = (n - 1) * q / 100
            lo = np.floor(at)
            pick = lambda r: np.where(some, np.minimum(start + np.where(some, r, 0), start + n - 1), 0).astype(int)  # noqa: B023, E731
            a, b = (np.where(some, xs[pick(r)], np.nan) if len(xs) else np.full(m, np.nan) for r in (lo, lo + 1))
            out[f"nd_p{q}"] = a + (b - a) * (at - lo)
        out |= {f"nd_ge{int(100 * s)}": np.bincount(p[ok], x[ok] >= s, m) / n for s in SHARES}
        for b in BANDS:
            k = np.isfinite(w[b])
            _, s = stats(w[b], k, b)
            low, high = np.full(m, np.inf), np.full(m, -np.inf)
            np.minimum.at(low, p[k], w[b][k])
            np.maximum.at(high, p[k], w[b][k])
            out |= s | {f"{b}_min": np.where(np.isfinite(low), low, np.nan), f"{b}_max": np.where(np.isfinite(high), high, np.nan)}
        both = w["t4"] - w["t5"]
        k = np.isfinite(both)
        out["t45"] = np.bincount(p[k], both[k], m) / count(k)
        bright = w["r1"] >= 0.3
        out["bright"], out["bright_snow"] = np.bincount(p[ok], bright[ok], m) / n, np.bincount(p[ok], (bright & (x >= 0.4))[ok], m) / n
    a, o = np.radians(places.latitude.to_numpy()), np.radians(places.longitude.to_numpy())
    up = np.column_stack([np.cos(a) * np.cos(o), np.cos(a) * np.sin(o), np.sin(a)])
    look = sat - up * 6.374e6
    out["angle"] = np.degrees(np.arccos((look * up).sum(1) / np.linalg.norm(look, axis=1)))
    d = pd.DataFrame(out)
    d.insert(0, "site_id", places.site_id.to_numpy())
    return d[np.bincount(p, seen, m) >= 10].reset_index(drop=True)


def passes_of(file: Path, places: pd.DataFrame) -> pd.DataFrame:
    """One row per place and pass from one day file of scripts/map/viirs_box.py."""
    parts = []
    with np.load(file) as z:
        for j, name in enumerate(z["names"]):
            v = {}
            for b in BANDS:
                scale, add = z[f"{j}_{b}_f"]
                raw = z[f"{j}_{b}"]
                v[b] = np.where(raw >= FIRST_FILL, np.nan, raw * scale + add)
            parts.append(describe(z[f"{j}_lat"], z[f"{j}_lon"], z[f"{j}_sat"], v, places).assign(file=str(name)))
    parts = [t for t in parts if len(t)]
    if not parts:
        return pd.DataFrame()
    t = pd.concat(parts, ignore_index=True)
    t["date"], t["sat"], t["pass_utc"] = t.file.str[:4] + "-" + t.file.str[4:6] + "-" + t.file.str[6:8], file.name[:3], t.file.str[10:14]
    # a circle cut by the edge of a file is measured in two parts a minute apart: keep the larger, as at the sites
    minutes = t.pass_utc.str[:2].astype(int) * 60 + t.pass_utc.str[2:].astype(int)
    t = t.assign(minutes=minutes).sort_values(["site_id", "date", "minutes"])
    t["orbit"] = (t.groupby(["site_id", "date"]).minutes.diff() > 20).groupby([t.site_id, t.date]).cumsum()
    t = t.sort_values("n").drop_duplicates(["site_id", "date", "orbit"], keep="last").drop(columns=["orbit", "minutes", "file"])
    return t.sort_values(["date", "pass_utc", "site_id"], ignore_index=True).round(4)


@contextmanager
def heard_from(sites: pd.DataFrame):
    """Inside this, a place listens to the sites in `sites` and to no other place, and never to a site that is the place itself."""
    known = set(sites.site_id)

    def distances(places: pd.DataFrame) -> np.ndarray:
        d = km(places, places)
        speaks = places.site_id.isin(known).to_numpy()
        return np.where(speaks[:, None] & (d >= OWN_KM), d, np.inf)
    with patch.object(round3, "distances", distances):
        yield


def inputs(t: live.Taught, places: pd.DataFrame, sites: pd.DataFrame, read: pd.DataFrame, noaa: Path, grounds: dict[str, np.ndarray], lead: int = 1,
           far: Path | None = None, beyond: bool = False) -> pd.DataFrame:
    """What `chances` gives the models of `t`, one row per place and day."""
    both = pd.concat([sites, places[~places.site_id.isin(sites.site_id)]], ignore_index=True)[["site_id", "latitude", "longitude", "elevation_m", "slope_deg", "aspect_sin", "aspect_cos"]]
    weather = mountain.season_features(noaa, both, grounds["noaa"], lead, far, beyond)
    read = read[read.site_id.isin(both.site_id)]
    needed = sorted({c for n in ("maloti", "noaa", "satellite") for c in t.cover[n][0]})
    with heard_from(sites):
        at = round8.inputs(round8.first_rows(weather, both), read, weather, weather[KEY], both, t.proto, needed)
    return at[at.site_id.isin(places.site_id)].sort_values(KEY, ignore_index=True)


def chances(t: live.Taught, places: pd.DataFrame, sites: pd.DataFrame, read: pd.DataFrame, noaa: Path, grounds: dict[str, np.ndarray],
            ecmwf: dict | None = None, lead: int = 1, far: Path | None = None, beyond: bool = False) -> pd.DataFrame:
    """Chances of lying snow at `places` for every day `noaa` allows. `read` holds the day readings of the places and of the sites, one per day
    from the first day to the last. The chance for day D uses readings up to D-1 and the run of D-1.
    With `lead` above 1 it uses readings and the run of D-`lead`; `t` must have been taught at that lead, and `far` holds the later hours of the runs."""
    if t.proto.image_lag_days(t.proto.lead_days_primary) != lead:
        raise ContractError("These models were taught at another lead")
    at = inputs(t, places, sites, read, noaa, grounds, lead, far, beyond)
    out = at[KEY].copy()
    for n in ("maloti", "noaa", "satellite"):
        columns, models = t.cover[n]
        out[n] = np.mean([m.predict_proba(at[columns])[:, 1] for m in models], axis=0)
    if ecmwf is not None:
        e = snowfall2.ready(ecmwf_rival.features(ecmwf, grounds["ecmwf"], places))
        columns, models = t.cover["ecmwf"]
        e = e[KEY].assign(ecmwf=np.mean([m.predict_proba(e[columns])[:, 1] for m in models], axis=0))
        out = out.merge(e, on=KEY, how="left", validate="1:1")
    if out[["maloti", "noaa", "satellite"]].isna().any().any():
        raise ContractError("A chance is missing")
    return out


def to_cells(lat, lon) -> tuple[np.ndarray, np.ndarray]:
    """Column and row (as numbers with a fraction) of a place among the 500 m cells: UTM zone 35 south, WGS 84, good to a metre here."""
    a, e2, k0 = 6378137.0, 0.0066943799901413165, 0.9996
    ep = e2 / (1 - e2)
    p, along = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float) - 27)
    n, t, c, q = a / np.sqrt(1 - e2 * np.sin(p) ** 2), np.tan(p) ** 2, ep * np.cos(p) ** 2, along * np.cos(p)
    m = a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * p - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * np.sin(2 * p)
             + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * np.sin(4 * p) - 35 * e2**3 / 3072 * np.sin(6 * p))
    east = 500_000 + k0 * n * (q + (1 - t + c) * q**3 / 6 + (5 - 18 * t + t**2 + 72 * c - 58 * ep) * q**5 / 120)
    north = 10_000_000 + k0 * (m + n * np.tan(p) * (q**2 / 2 + (5 - t + 9 * c + 4 * c**2) * q**4 / 24 + (61 - 58 * t + t**2 + 600 * c - 330 * ep) * q**6 / 720))
    return (east - EAST0) / CELL_M, (NORTH0 - north) / CELL_M


def cells_near(places: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(place row, cell number) for every 500 m cell whose middle lies within 3 km of a place."""
    x, y = to_cells(places.latitude, places.longitude)
    k = int(RADIUS_M / CELL_M) + 1
    dy, dx = (v.ravel() for v in np.mgrid[-k:k + 1, -k:k + 1])
    c, r = np.floor(x)[:, None] + dx, np.floor(y)[:, None] + dy
    inside = np.hypot(c + 0.5 - x[:, None], r + 0.5 - y[:, None]) * CELL_M <= RADIUS_M
    inside &= (c >= 0) & (c < NX) & (r >= 0) & (r < NY)
    p = np.broadcast_to(np.arange(len(places))[:, None], c.shape)
    return p[inside], (r * NX + c)[inside].astype(int)
