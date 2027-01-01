"""One day of the snow map, from readings and forecasts already fetched (docs/SNOW_MAP_DESIGN.md)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from maloti import everywhere, fine, live, looks, mountain

LOWEST_M = 1800.0


def cells(t: live.Taught, second, day: pd.Timestamp, read: pd.DataFrame, noaa: Path, grounds: dict[str, np.ndarray], sites: pd.DataFrame, places: pd.DataFrame,
          ground: fine.Ground, known: np.ndarray, chunk: int = 450, lead: int = 1, far: Path | None = None, circles=None) -> np.ndarray:
    """The chance that each 500 m cell is white on the morning of `day`. Ground below 1,800 m is nan. `second` holds
    both versions of the second step, and `known` what the satellites have seen of each cell of high ground (looks.Memory.inputs).
    `lead` is how many days before `day` the newest run and images are; above 1, `far` holds the later hours of the runs. `circles` may
    take the place of `everywhere.chances`: given some places it returns site_id, date and the chance `maloti`."""
    circles = circles or (lambda some: everywhere.chances(t, some, sites, read, noaa, grounds, None, lead, far, True))
    parts = [circles(places.iloc[k:k + chunk]) for k in range(0, len(places), chunk)]
    q = pd.concat(parts, ignore_index=True)
    c = ground.spread(q[q.date == day].set_index("site_id").loc[places.site_id, "maloti"].to_numpy())
    high = ground.high(LOWEST_M)
    w = mountain.season_features(noaa, places, grounds["noaa"], lead, far, True)
    w = w[w.date == day].set_index("site_id").loc[places.site_id, fine.WEATHER].to_numpy("float32")
    k = np.flatnonzero(high)
    c[k] *= looks.share(*second, np.column_stack([ground.inputs(k, day, w), known]))
    return np.where(high, np.clip(c, 0, 1), np.nan)
