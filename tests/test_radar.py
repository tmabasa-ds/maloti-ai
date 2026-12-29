import numpy as np
import pandas as pd
import pytest

from maloti import radar


def passes():
    d = pd.DataFrame([(s, t, 1) for s in "ab" for y in (2018, 2019) for t in pd.date_range(f"{y}-05-01", periods=8, freq="12D")], columns=["site_id", "date", "orbit"])
    return d, np.full((len(d), 2, 4, 4), -10.0)


def test_change_is_measured_from_other_winters():
    d, box = passes()
    box[3] -= 4
    f = radar.changes(d, box).set_index(["site_id", "date"])
    hit = f.loc[("a", d.date[3])]
    assert hit.vv_mean == pytest.approx(-4) and hit.both_drop2 == 1
    assert (f.drop(index=("a", d.date[3])).vv_mean.abs() < 1e-6).all()


def test_a_pass_that_misses_most_of_the_box_is_left_out():
    d, box = passes()
    box[0, :, :3] = np.nan
    assert len(radar.changes(d, box)) == len(d) - 1


def test_readings_either_side_leave_out_the_day_itself():
    r = pd.DataFrame({"site_id": "a", "date": pd.date_range("2018-05-01", periods=6), "y": [1, np.nan, np.nan, np.nan, 0, 1]})
    s = radar.either_side(r).set_index("date")
    assert list(s.before.iloc[1:4])[:2] == [1, 1] and np.isnan(s.before.iloc[3])
    assert np.isnan(s.after.iloc[1]) and list(s.after.iloc[2:5]) == [0, 0, 1]


def test_cutoff_and_sealed_winters(tmp_path):
    bare = np.arange(1000) / 1000
    assert (bare > radar.cutoff(bare)).mean() <= 0.05
    with pytest.raises(ValueError):
        radar.load(tmp_path, pd.DataFrame(), (2025,))
