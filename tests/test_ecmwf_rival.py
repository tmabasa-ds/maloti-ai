"""The tougher ECMWF rival: fair folds, no missing inputs, no peeking."""
import numpy as np
import pandas as pd
import pytest

from maloti import ecmwf_rival as er
from maloti.protocol import load_protocol
from maloti.providers import gefs
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")
SITES = pd.DataFrame({"site_id": ["a", "b"], "latitude": [-29.4, -29.6], "longitude": [28.6, 28.9], "elevation_m": [2900.0, 3100.0], "slope_deg": 10.0, "aspect_sin": 0.0, "aspect_cos": 1.0})


def test_past_stops_before_the_exam_and_most_leaves_out_only_the_scored_winter():
    winters = [2018, 2019, 2021, 2022]
    assert er.folds(winters, "past") == [([2018, 2019], [2021, 2022])]
    assert er.folds(winters, "most") == [([2018, 2019, 2022], [2021]), ([2018, 2019, 2021], [2022])]


def test_features_know_the_height_and_never_look_ahead():
    shape = (8, 5, 5, len(gefs.LATS), len(gefs.LONS))
    rng = np.random.default_rng(0)
    f = {"runs": pd.date_range("2022-04-30", periods=8), "precip": rng.exponential(1, shape), "temp": rng.normal(273, 3, shape)}
    ground = np.full(shape[-2:], 2500.0)
    d = er.features(f, ground, SITES)
    assert not d.isna().any().any() and set(er.columns("ens")) <= set(d)
    cold = d.groupby("site_id").temp_mean_c.mean()
    assert cold["b"] < cold["a"]
    later = {**f, "precip": f["precip"].copy(), "temp": f["temp"].copy()}
    later["precip"][5:], later["temp"][5:] = 9.0, 250.0
    e = er.features(later, ground, SITES)
    early = d.date < pd.Timestamp("2022-05-06")
    pd.testing.assert_frame_equal(d[early], e[early])


def test_scored_winters_cannot_train():
    d = pd.DataFrame({"winter": [2021, 2022], "y": [0.0, 1.0], "x": [0.0, 1.0]})
    for plan in ([([2021, 2022], [2022])], [([2021], [2025])]):
        with pytest.raises(ContractError):
            er.cover(d, ["x"], plan, PROTO)
