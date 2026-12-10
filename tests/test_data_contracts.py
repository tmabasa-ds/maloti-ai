import numpy as np
import pandas as pd
import pytest

from maloti.audit import audit_tables
from maloti.dataset import cycle_labels, prepare, require_weather_coverage
from maloti.schemas import ContractError, validate_observations, validate_weather


def test_cloud_is_not_no_snow(data, proto):
    s, o, w = data
    o.loc[0, "valid_fraction"] = 0
    o.loc[0, ["snow_pixel_share", "snow_pixel_share_ndsi10"]] = 0
    r = prepare(s, o, w, proto)
    assert pd.isna(r.iloc[0].y) and not r.iloc[0].eligible


def test_wrong_issue_time_rejected(data, proto):
    s, o, w = data
    w.loc[0, "run_utc"] = w.loc[0, "date"]
    with pytest.raises(ValueError, match="issue"):
        prepare(s, o, w, proto)


def test_timezone_aware_run_strings_are_accepted(data, proto):
    s, o, w = data
    w["run_utc"] = (w.date - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    prepare(s, o, w, proto)


def test_duplicate_rejected(data, proto):
    s, o, w = data
    with pytest.raises(ValueError, match="Duplicate"):
        prepare(s, pd.concat([o, o.iloc[:1]]), w, proto)


def test_label_and_validity_boundaries(data, proto):
    s, o, w = data
    o = o.iloc[:5].copy().reset_index(drop=True)
    o["valid_fraction"] = [.70, .69, 1.0, 1.0, 1.0]
    o["snow_pixel_share"] = [.07, .0, .05, .0499, .0]
    y = prepare(s, o, w, proto).y
    assert y.iloc[0] == 1 and np.isnan(y.iloc[1]) and y.iloc[2] == 1 and y.iloc[3] == 0 and y.iloc[4] == 0


def test_lag_is_exact_calendar_lag_not_row_shift(data, proto):
    s, o, w = data
    o = o[(o.site_id == "S00") & (o.date <= "2024-05-06")].copy()
    o["valid_fraction"], o["snow_pixel_share"] = 1.0, 0.0
    o = o[o.date != "2024-05-02"]
    lag = prepare(s, o, w, proto).set_index("date").lag2_snow
    assert np.isnan(lag[pd.Timestamp("2024-05-04")])
    assert lag[pd.Timestamp("2024-05-03")] == 0 and lag[pd.Timestamp("2024-05-05")] == 0


def test_weather_gap_is_an_error_not_a_silent_drop(data, proto):
    s, o, w = data
    w = w.drop(w.sample(frac=.05, random_state=0).index)
    d = prepare(s, o, w, proto)
    with pytest.raises(ValueError, match="Weather missing"):
        require_weather_coverage(d, proto["gates"]["max_weather_missing_share"])


def test_missing_site_metadata_rejected(data, proto):
    s, o, w = data
    with pytest.raises(ValueError, match="site metadata"):
        prepare(s.iloc[1:], o, w, proto)


def test_prepare_does_not_mutate_inputs(data, proto):
    s, o, w = data
    o["date"] = o.date.astype(str)
    before = o.copy()
    prepare(s, o, w, proto)
    pd.testing.assert_frame_equal(o, before)


@pytest.mark.parametrize("col,val,match", [("snowfall_cm", -1.0, "Negative"), ("humidity_mean", 120.0, "Humidity"), ("temp_mean_c", 90.0, "Temperature")])
def test_implausible_weather_rejected(data, proto, col, val, match):
    _, _, w = data
    w.loc[0, col] = val
    with pytest.raises(ContractError, match=match):
        validate_weather(w, "ecmwf_ifs")


def test_wrong_model_and_missing_columns_rejected(data):
    _, o, w = data
    w["model"] = "gfs"
    with pytest.raises(ContractError, match="Unexpected forecast model"):
        validate_weather(w, "ecmwf_ifs")
    with pytest.raises(ContractError, match="missing columns"):
        validate_observations(o.drop(columns=["valid_fraction"]))


def test_snow_cannot_exceed_valid_pixels(data):
    _, o, _ = data
    o.loc[0, "valid_fraction"], o.loc[0, "snow_pixel_share"] = 0.5, 0.6
    with pytest.raises(ContractError, match="Snow exceeds"):
        validate_observations(o)


def test_cycle_labels_follow_documented_switch(proto):
    cut = proto["forecast"]["cycle_50r1_first_run_utc"]
    lab = cycle_labels(["2026-05-12T00:00", "2026-05-12T06:00", "2026-05-13T00:00", "2024-06-01T00:00", None], cut).tolist()
    assert lab == ["49R1", "50R1", "50R1", "49R1", None]


def test_audit_event_columns_never_expose_sealed_seasons(data, proto):
    s, o, w = data
    d = prepare(s, o, w, proto)
    t = audit_tables(d, s, proto)["year"].set_index("year")
    assert t.loc[2024, "development_events"] > 0
    assert t.loc[[2025, 2026], "development_events"].isna().all() and t.loc[[2025, 2026], "development_event_rate"].isna().all()
    for name, table in audit_tables(d, s, proto).items():
        assert "y" not in table.columns, name


def test_write_json_is_atomic_and_leaves_no_temp_files(tmp_path):
    from maloti.util import read_json, write_json

    target = tmp_path / "sub" / "record.json"
    write_json(target, {"a": 1})
    with pytest.raises(TypeError):
        write_json(target, {"a": object()})
    assert read_json(target) == {"a": 1}
    write_json(target, {"a": 2})
    assert read_json(target) == {"a": 2}
    assert [p.name for p in target.parent.iterdir()] == ["record.json"]
