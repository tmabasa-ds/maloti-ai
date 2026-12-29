"""ECMWF's forecast beside our own chances: no scored winter trains, and a day without a run keeps our chance."""
import numpy as np
import pandas as pd
import pytest

from maloti import ecmwf_input as ec
from maloti.protocol import load_protocol
from maloti.providers import gefs
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")
SITES = pd.DataFrame({"site_id": ["a", "b"], "latitude": [-29.4, -29.6], "longitude": [28.6, 28.9], "elevation_m": [2900.0, 3100.0]})


def test_a_missing_run_is_left_out_and_does_not_reach_later_days():
    shape = (6, 1, 5, len(gefs.LATS), len(gefs.LONS))
    f = {"runs": pd.date_range("2022-04-30", periods=6), "precip": np.arange(6.0)[:, None, None, None, None] * np.ones(shape), "temp": np.full(shape, 270.0)}
    f["precip"][2], f["temp"][2] = np.nan, np.nan
    d = ec.features(f, np.full(shape[-2:], 2900.0), SITES)
    assert pd.Timestamp("2022-05-03") not in set(d.date) and not d.isna().any().any()
    a = d[d.site_id == "a"].set_index("date")
    assert a.ec_past1_snow_log[pd.Timestamp("2022-05-06")] == a.ec_snow_log[pd.Timestamp("2022-05-05")]
    assert a.ec_past1_snow_log[pd.Timestamp("2022-05-04")] == a.ec_snow_log[pd.Timestamp("2022-05-04")]


def test_our_chance_stands_where_ecmwf_is_missing():
    ours = pd.DataFrame({"ours": [0.1, 0.2, 0.3]})
    assert ec.in_use(ours, pd.Series([0.9], index=[1])).tolist() == [0.1, 0.9, 0.3]


def test_scored_and_sealed_winters_cannot_train():
    d = pd.DataFrame({"winter": [2018, 2019], "y": [0, 1], "ours_odds": [0.0, 1.0]})
    for train, scored in (([2018, 2019], [2019]), ([2018], [2025])):
        with pytest.raises(ContractError):
            ec.stack_cover(d, ["ours_odds"], train, scored, PROTO)


def test_answers_of_the_scored_winter_change_nothing():
    rng = np.random.default_rng(0)
    d = pd.DataFrame({"winter": np.repeat([2018, 2019, 2021], 200), "ours_odds": rng.normal(size=600), "ec_snow_log": rng.exponential(size=600)})
    d["y"] = (d.ec_snow_log + rng.normal(size=600) > 1.5).astype(float)
    p = ec.stack_cover(d, ["ours_odds", "ec_snow_log"], [2018, 2019], [2021], PROTO)
    q = ec.stack_cover(d.assign(y=np.where(d.winter == 2021, 1 - d.y, d.y)), ["ours_odds", "ec_snow_log"], [2018, 2019], [2021], PROTO)
    assert np.allclose(p, q) and len(p) == 200
