import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import ai_weather as aw_read
from maloti.providers import ai_weather as aw
from maloti.providers import era5, gefs

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts" / "data"))
import snowfall_stand_in as si  # noqa: E402


def test_places_in_the_store():
    assert era5.place(pd.Timestamp("1959-01-01"), 0) == 0 and era5.place(pd.Timestamp("1959-01-02"), 6) == 5


def test_test_winters_are_refused(tmp_path):
    for y in (2020, 2023, 2025, 2026):
        with pytest.raises(ValueError):
            era5.fetch(y, tmp_path / "x.npz")


def test_a_winter_has_the_shared_layout(tmp_path, monkeypatch):
    from numcodecs import Blosc

    monkeypatch.setattr(gefs, "_get", lambda *a, **k: Blosc().encode(np.array([90, 89.75], "<f4")))
    monkeypatch.setattr(aw, "blosc_part", lambda url, first, count: np.full(count, 280 if "temperature" in url else 0.002, "<f4"))
    era5.fetch(2007, tmp_path / "era5_2007.npz", 2)
    f = aw_read.load(tmp_path / "era5_2007.npz")
    assert f["precip"].shape == (153, 1, 5, len(gefs.LATS), len(gefs.LONS)) and np.allclose(f["precip"], 2)


def test_no_scored_winter_trains():
    with pytest.raises(ValueError):
        si._fit(("own", si.RECIPES["own"], {2001, 2002}, {2002}, (), None))
