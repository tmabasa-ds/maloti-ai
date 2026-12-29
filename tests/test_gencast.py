"""WeatherNext 2 as a rival: the right files, and a range that draws whole weeks."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti.providers import weathernext

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts" / "data"))
import gencast_run  # noqa: E402


def test_chunk_is_the_midnight_run_and_the_right_step():
    assert weathernext.chunk("2m_temperature", pd.Timestamp("2022-01-02"), 6).endswith("2m_temperature/4.0.0.0.0")
    assert weathernext.chunk("2m_temperature", pd.Timestamp("2022-04-30"), 30).endswith("2m_temperature/476.0.4.0.0")


def test_compare_draws_weeks_and_drops_the_best_one():
    dates = pd.date_range("2022-05-01", periods=70)
    y = (np.arange(70) // 7 == 3).astype(int)
    p = pd.DataFrame({"date": dates, "y": y, "good": y * 0.9, "poor": 0.005})
    g = gencast_run.compare(p, "good", "poor", 500, 1)
    assert g["weeks"] == 10 and g["skill"] > 0.98
    p["good"] = np.where(y == 1, 0.9, 0.01)
    assert not gencast_run.compare(p, "good", "poor", 500, 1)["without_best_week"] > 0


def test_every_scored_rival_is_taught():
    assert {r.rsplit("_", 1)[0] for r in gencast_run.COVER} == {"ecmwf_taught", "era5_taught", "own_days"}
