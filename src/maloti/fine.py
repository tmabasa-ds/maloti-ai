"""The second step of the snow map: the chance that one 500 m cell is white, given that its 3 km circle is snowy (docs/SNOW_MAP_DESIGN.md, part 2)."""
from __future__ import annotations

import hashlib
import json
import lzma
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.ndimage import convolve
from scipy.spatial import Delaunay

from maloti.everywhere import CELL_M, NX, NY, RADIUS_M, to_cells
from maloti.schemas import ContractError

ROOT = Path(__file__).resolve().parents[2]
WEATHER = ["site_pack_log", "site_snow_mm", "site_recent_3d_log", "site_recent_10d_log", "site_temp_mean_c", "site_melt_degree_days"]
CELL = ["height", "above_circle", "slope", "north", "east", "season_sin", "season_cos"]


def _circle() -> np.ndarray:
    k = int(RADIUS_M // CELL_M)
    d = np.hypot(*np.mgrid[-k:k + 1, -k:k + 1]) * CELL_M <= RADIUS_M
    return d.astype("float32")


def around(cells: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Share of the circle around each cell that was seen, and that was seen white."""
    c, n = _circle(), _circle().sum()
    return tuple(convolve(v.astype("float32"), c, mode="constant") / n for v in (cells > 0, cells == 2))


@dataclass
class Ground:
    cell: dict[str, np.ndarray]  # flat arrays, one value a cell
    corner: np.ndarray  # the three places around each cell
    weight: np.ndarray
    inside: np.ndarray

    @classmethod
    def load(cls, folder: Path = ROOT / "data" / "map") -> Ground:
        with np.load(folder / "cells.npz") as z:
            v = {k: z[k] for k in z.files}
        c = _circle()
        mean = convolve(v["height"], c, mode="nearest") / c.sum()
        cell = {"height": v["height"], "above_circle": v["height"] - mean, "slope": v["slope"], "north": v["north"], "east": v["east"]}
        p = pd.read_csv(folder / "places.csv.gz")
        x, y = to_cells(p.latitude, p.longitude)
        t = Delaunay(np.column_stack([x, y]))
        yy, xx = np.mgrid[:NY, :NX] + 0.5
        at = np.column_stack([xx.ravel(), yy.ravel()])
        s = t.find_simplex(at)
        m = t.transform[s]
        two = np.einsum("nij,nj->ni", m[:, :2], at - m[:, 2])
        return cls({k: a.ravel().astype("float32") for k, a in cell.items()}, t.simplices[s], np.column_stack([two, 1 - two.sum(1)]).astype("float32"), s >= 0)

    def high(self, lowest: float) -> np.ndarray:
        return (self.cell["height"] >= lowest) & self.inside

    def spread(self, at_places: np.ndarray) -> np.ndarray:
        """Values at the places carried to every cell, in a straight line between the three places around it."""
        v = at_places[self.corner]
        return np.einsum("nk,nk...->n...", self.weight, v)

    def inputs(self, k: np.ndarray, day: pd.Timestamp, weather: np.ndarray) -> np.ndarray:
        angle = 2 * np.pi * day.day_of_year / 365.25
        season = np.tile(np.array([np.sin(angle), np.cos(angle)], "float32"), (len(k), 1))
        w = np.einsum("nk,nkf->nf", self.weight[k], weather[self.corner[k]])
        return np.column_stack([*(self.cell[c][k] for c in CELL[:5]), season, w]).astype("float32")


def load(folder: Path, name: str = "fine"):
    about = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    raw = (folder / f"{name}.pkl.xz").read_bytes()
    if hashlib.sha256(raw).hexdigest() != about["sha256"]:
        raise ContractError("The model file is not the one on record")
    return pickle.loads(lzma.decompress(raw)), about
