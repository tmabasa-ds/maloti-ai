"""GenCast brought to the same periods as its teachers, without looking past the hours it has."""
import numpy as np
import pandas as pd
import pytest

from maloti import gencast
from maloti.schemas import ContractError

RUNS = pd.date_range("2022-04-30", periods=6)


def six_hourly():
    """The same weather in 6-hour detail, and a 12-hour forecast that is exactly right about it."""
    rng = np.random.default_rng(0)
    rain, temp = rng.exponential(1, (4 * 8, 2, 3)), rng.normal(275, 5, (4 * 8, 2, 3))  # period k covers hours 6k to 6k + 6, temperature at its end
    pick = lambda v: np.stack([v[4 * r:4 * r + 5] for r in range(6)])[:, None]  # noqa: E731
    return rain, temp, {"runs": RUNS, "precip": pick(rain), "temp": pick(temp)}


@pytest.mark.parametrize(("kind", "first"), [("gencast_00", 0), ("gencast_06", 1)])
def test_a_perfect_coarse_forecast_equals_its_thinned_teacher(kind, first):
    rain, temp, fine = six_hourly()
    ends = [first + 2 * k + 1 for k in range(len(gencast.KINDS[kind]))]
    coarse = {"runs": RUNS, "precip": np.stack([[rain[4 * r + e - 1] + rain[4 * r + e] for e in ends] for r in range(6)])[:, None],
              "temp": np.stack([[temp[4 * r + e] for e in ends] for r in range(6)])[:, None]}
    a, b = gencast.rival(coarse, kind), gencast.thin(fine, kind)
    for v in ("precip", "temp"):
        assert a[v].shape == (6, 1, 5, 2, 3)
        np.testing.assert_allclose(a[v][:-1], b[v][:-1])  # the last run has no next day to finish its last window


def test_wrong_steps_are_refused():
    with pytest.raises(ContractError):
        gencast.rival({"runs": RUNS, "precip": np.zeros((6, 1, 2, 2, 3)), "temp": np.zeros((6, 1, 2, 2, 3))}, "gencast_00")


def test_compare_reports_each_winter():
    d = pd.concat([pd.DataFrame({"date": pd.date_range(f"{y}-05-01", periods=70)}) for y in (2022, 2023)], ignore_index=True).assign(winter=lambda x: x.date.dt.year)
    y = np.arange(140) % 9 == 0
    g = gencast.compare(d.assign(y=y.astype(int), good=np.where(y, 0.8, 0.05), poor=0.11), "good", "poor", 300, 1)
    assert g["winters_better"] == 2 and g["skill_95pct"][0] > 0 and set(g["by_winter"]) == {2022, 2023}
