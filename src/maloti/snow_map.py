"""One day of the snow map, from readings and forecasts already fetched (docs/SNOW_MAP_DESIGN.md)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from maloti import everywhere, fine, live, mountain

LOWEST_M = 1800.0


def cells(t: live.Taught, second, day: pd.Timestamp, read: pd.DataFrame, noaa: Path, grounds: dict[str, np.ndarray], sites: pd.DataFrame, places: pd.DataFrame,
          ground: fine.Ground, chunk: int = 450) -> np.ndarray:
    """The chance that each 500 m cell is white on the morning of `day`. Ground below 1,800 m is nan. `second` is the second step, or None to show circles."""
    parts = [everywhere.chances(t, places.iloc[k:k + chunk], sites, read, noaa, grounds) for k in range(0, len(places), chunk)]
    q = pd.concat(parts, ignore_index=True)
    c = ground.spread(q[q.date == day].set_index("site_id").loc[places.site_id, "maloti"].to_numpy())
    high = ground.high(LOWEST_M)
    if second is not None:
        w = mountain.season_features(noaa, places, grounds["noaa"])
        w = w[w.date == day].set_index("site_id").loc[places.site_id, fine.WEATHER].to_numpy("float32")
        k = np.flatnonzero(high)
        c[k] *= second.predict_proba(ground.inputs(k, day, w))[:, 1]
    return np.where(high, np.clip(c, 0, 1), np.nan)
