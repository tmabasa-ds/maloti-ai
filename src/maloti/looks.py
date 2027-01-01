"""What VIIRS last saw of each 500 m cell, for the second step of the snow map (docs/SNOW_MAP_2_DESIGN.md).

The snow reader says how cloudy a place's 3 km circle was in each pass. Here the pixels themselves are laid on the cells, and the reader's answer
decides how much each pass counts. Everything for the morning of day D comes from images up to the afternoon of D-1.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from maloti.everywhere import CELL_M, FIRST_FILL, NX, to_cells
from maloti.fine import CELL, WEATHER, Ground

REACH_M = 900.0  # a cell takes the nearest pixel, never one farther off than this
CLEAR = 0.5
LOOK = ["nd", "r1"]
LAST_ND = len(CELL) + len(WEATHER)  # the looks follow the inputs of version 1


def _pixels(z, j: int) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    v = {}
    for b in ("r1", "r3"):
        scale, add = z[f"{j}_{b}_f"]
        raw = z[f"{j}_{b}"]
        v[b] = np.where(raw >= FIRST_FILL, np.nan, raw * scale + add)
    return z[f"{j}_lat"], z[f"{j}_lon"], v


def passes(file: Path, cells: np.ndarray) -> list[tuple[list[str], dict[str, np.ndarray]]]:
    """Each pass of a day file of scripts/map/viirs_box.py laid on `cells` (cell numbers): the HHMM of its files, and the pixel nearest to each cell."""
    at = np.column_stack([cells % NX + 0.5, cells // NX + 0.5])
    out = []
    with np.load(file) as z:
        names = [str(n) for n in z["names"]]
        minute = np.array([int(n[10:12]) * 60 + int(n[12:14]) for n in names], dtype=int)
        order = np.argsort(minute, kind="stable")
        groups: list[list[int]] = []
        for j in order:
            if groups and minute[j] - minute[groups[-1][-1]] <= 20:
                groups[-1].append(j)
            else:
                groups.append([j])
        for g in groups:
            got = [_pixels(z, j) for j in g]
            lat, lon = (np.concatenate([p[k] for p in got]) for k in (0, 1))
            r1, r3 = (np.concatenate([p[2][b] for p in got]) for b in ("r1", "r3"))
            k = np.isfinite(r1) & np.isfinite(r3) & (r1 + r3 > 0)
            if not k.any():
                continue
            x, y = to_cells(lat[k], lon[k])
            far, i = cKDTree(np.column_stack([x, y])).query(at, distance_upper_bound=REACH_M / CELL_M)
            hit = np.isfinite(far)
            i = np.where(hit, i, 0)
            nd = ((r1 - r3) / (r1 + r3))[k][i]
            out.append(([names[j][10:14] for j in g], {"nd": np.where(hit, nd, np.nan).astype("float32"), "r1": np.where(hit, r1[k][i], np.nan).astype("float32")}))
    return out


def one_day(files: list[Path], read: pd.DataFrame, places: pd.DataFrame, ground: Ground, cells: np.ndarray) -> dict[str, np.ndarray]:
    """One day's look at each cell. `read` holds the snow reader's answer for each place and pass of that day. The clearest pass counts most."""
    total = {n: np.zeros(len(cells)) for n in LOOK}
    weight = np.zeros(len(cells))
    cloud = np.ones(len(cells))
    for f in files:
        r = read[read.sat == f.name[:3]]
        for times, v in passes(f, cells):
            c = r[r.pass_utc.isin(times)].drop_duplicates("site_id").set_index("site_id").cloud.reindex(places.site_id).fillna(1.0).to_numpy()
            c = np.where(np.isfinite(v["nd"]), ground.spread(c)[cells], 1.0)
            w = np.where(np.isfinite(v["nd"]), np.clip(1 - c, 1e-6, None), 0.0)
            for n in LOOK:
                total[n] += w * np.nan_to_num(v[n])
            weight += w
            cloud = np.minimum(cloud, c)
    with np.errstate(invalid="ignore", divide="ignore"):
        return {n: (t / weight).astype("float32") for n, t in total.items()} | {"cloud": cloud.astype("float32")}


def share(one, two, x: np.ndarray) -> np.ndarray:
    """The chance that a cell is white, given that its circle is snowy. A cell with no clear look yet keeps version 1."""
    k = np.isfinite(x[:, LAST_ND])
    out = np.empty(len(x))
    if k.any():
        out[k] = two.predict_proba(x[k])[:, 1]
    if (~k).any():
        out[~k] = one.predict_proba(x[~k, :LAST_ND])[:, 1]
    return out


class Memory:
    """The looks so far, oldest first. `inputs` gives what is known after the last one."""

    def __init__(self, n: int):
        self.nd, self.r1, self.amount = (np.full(n, np.nan, "float32") for _ in range(3))
        self.age = np.full(n, np.nan, "float32")
        self.eve: dict[str, np.ndarray] = {}

    def add(self, look: dict[str, np.ndarray], amount: np.ndarray, snow: np.ndarray) -> None:
        """`amount` and `snow` are the reader's answers for the day, spread from the places to the cells."""
        self.age += 1
        k = (look["cloud"] < CLEAR) & np.isfinite(look["nd"])
        self.nd[k], self.r1[k], self.amount[k], self.age[k] = look["nd"][k], look["r1"][k], amount[k], 1
        self.eve = {"nd": look["nd"], "cloud": look["cloud"], "amount": amount, "snow": snow}

    def inputs(self) -> np.ndarray:
        e = self.eve
        return np.column_stack([self.nd, self.r1, self.age, self.amount, e["nd"], e["cloud"], e["amount"], e["snow"]]).astype("float32")
