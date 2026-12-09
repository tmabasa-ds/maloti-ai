import numpy as np
import pandas as pd
import pytest

from maloti.evaluation import bootstrap_paired, evaluate, km_between, sites_within_km
from maloti.experiment import prepare_all
from maloti.models import build_models


def test_evaluate_known_value():
    m = evaluate([0, 0, 1, 1], [.1, .2, .8, .9])
    assert m["brier"] == pytest.approx((.01 + .04 + .04 + .01) / 4) and m["roc_auc"] == 1.0 and m["events"] == 2


def test_evaluate_rejects_single_class():
    with pytest.raises(ValueError, match="one class"):
        evaluate([0, 0, 0], [.1, .2, .3])


def test_bootstrap_recovers_constant_effect():
    dates = pd.date_range("2025-06-01", periods=120)
    rng = np.random.default_rng(0)
    y = (rng.random(120) < .3).astype(int)
    f = pd.DataFrame({"date": dates, "y": y, "ref": .3, "mod": np.where(y == 1, .5, .15)})
    r = bootstrap_paired(f, "ref", "mod", 500, 7, 1)
    assert r["skill_95pct"][0] > 0 and r["delta_brier_95pct"][0] > 0


def test_bootstrap_is_deterministic_and_resamples_blocks():
    dates = pd.date_range("2025-06-01", periods=60)
    f = pd.DataFrame({"date": dates, "y": [0, 1] * 30, "ref": .5, "mod": .4})
    a, b = bootstrap_paired(f, "ref", "mod", 200, 7, 3), bootstrap_paired(f, "ref", "mod", 200, 7, 3)
    assert a == b and a["n_blocks"] == 9


def test_distance_and_buffer():
    assert km_between(-29, 28, -29, 28) == pytest.approx(0)
    assert km_between(0, 0, 0, 1) == pytest.approx(111.2, abs=.5)
    s = pd.DataFrame({"site_id": ["A", "B", "C"], "latitude": [0, 0, 0], "longitude": [0, .2, 2.0]})
    assert sites_within_km("A", s, 40) == {"A", "B"}


def test_models_use_documented_features_and_no_early_stopping(proto):
    m = build_models(proto)
    assert m["terrain_boosting"][1].get_params()["early_stopping"] is False
    assert set(proto.feature_group("static")) <= set(m["terrain_logistic"][0])
    assert not set(proto.feature_group("static")) & set(m["weather_only"][0])
    assert "site_id" in m["weather_site_effects"][0] and "site_id" not in m["terrain_logistic"][0]


def test_prepare_all_is_deterministic(data, proto):
    s, o, w = data
    a, b = prepare_all(s, o, w, proto), prepare_all(s, o, w, proto)
    pd.testing.assert_frame_equal(a, b)
