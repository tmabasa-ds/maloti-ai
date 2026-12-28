"""Round 3 inputs: nothing from after the forecast is made, and the sums since the last look start on the right day."""
import numpy as np
import pandas as pd
import pytest

from maloti import round3

DAYS = pd.date_range("2016-05-01", periods=12)
SITES = pd.DataFrame({"site_id": ["A", "B"], "latitude": [-29.0, -29.1], "longitude": [29.0, 29.0]})
LAG, MAX_AGE = 2, 7


def inputs(shares=None, snow=None, thaw=None, aqua=None):
    s = pd.DataFrame({"date": np.repeat(DAYS, 2), "site_id": ["A", "B"] * 12, "strict": 0.0, "wide": 0.0}) if shares is None else shares
    w = s[["date", "site_id"]].assign(site_snow_24h_mm=0.0 if snow is None else snow, site_snow_last_6h_mm=0.0, site_thaw_24h=0.0 if thaw is None else thaw, site_thaw_last_6h=0.0)
    w = w.assign(**{c.replace("site_", "grid_"): w[c] / 2 for c in w if c.startswith("site_") and c != "site_id"})
    return round3.one_winter(s, w, SITES, LAG, MAX_AGE, aqua).set_index(["site_id", "date"]).sort_index()


def shares(**at):
    """Clear and bare at site A only on the named days, cloudy everywhere else; site B is always cloudy."""
    s = pd.DataFrame({"date": np.repeat(DAYS, 2), "site_id": ["A", "B"] * 12, "strict": np.nan, "wide": np.nan})
    for day, value in at.items():
        s.loc[(s.site_id == "A") & (s.date == DAYS[int(day[1:])]), ["strict", "wide"]] = value
    return s


def test_later_looks_change_nothing():
    a, b = inputs(shares(d2=0.5)), inputs(shares(d2=0.5, d7=0.9))
    before = slice(DAYS[0], DAYS[8])
    pd.testing.assert_frame_equal(a.loc[("A", before), :], b.loc[("A", before), :])
    assert b.loc[("A", DAYS[9]), "wide_share"] == 0.9


def test_later_forecasts_change_nothing():
    late = np.where(np.repeat(DAYS, 2) > DAYS[6], 50.0, 0.0)
    a, b = inputs(shares(d2=0.5)), inputs(shares(d2=0.5), snow=late, thaw=late)
    pd.testing.assert_frame_equal(a.loc[("A", slice(DAYS[0], DAYS[6])), :], b.loc[("A", slice(DAYS[0], DAYS[6])), :])
    assert b.loc[("A", DAYS[7]), "since_thaw"] == 50


def test_sums_cover_the_look_day_up_to_the_forecast_day():
    # Row t holds the run issued on day t-1, so with a look on day 2 the runs of days 2, 3 and 4 (rows 3, 4, 5) count for day 5.
    row = np.repeat(np.arange(12), 2)
    d = inputs(shares(d2=0.5), snow=10.0 ** (row - 3) * (row >= 2) * (row <= 6))
    assert np.expm1(d.loc[("A", DAYS[5]), "since_snow_log"]) == pytest.approx(1 + 10 + 100)
    assert d.loc[("A", DAYS[5]), "since_snow_days"] == 2


def test_warmth_fades_the_look():
    d = inputs(shares(d2=0.5), thaw=5 / 3)
    assert d.loc[("A", DAYS[5]), "look_left"] == pytest.approx(0.5 * np.exp(-1))


def test_the_no_terrain_rival_never_sees_the_site_height():
    d = inputs(shares(d2=0.5), thaw=5 / 3)
    assert d.loc[("A", DAYS[5]), "grid_since_thaw"] == pytest.approx(d.loc[("A", DAYS[5]), "since_thaw"] / 2)
    own = [c for c in round3.FAIR[round3.NO_TERRAIN] if c.startswith("site_") or c in round3.SINCE or c in ("slope_deg", "aspect_sin", "aspect_cos", "elevation_m")]
    assert own == []


def test_a_certain_win_and_a_certain_tie():
    p = pd.DataFrame({"date": DAYS, "winter": 2016, "y": 1.0, "good": 0.9, "bad": 0.1, "same": 0.9})
    assert round3.chance_of_yes(p, "good", ["bad"], 1, 50, 0, worlds=5) == 1
    assert round3.chance_of_yes(p, "good", ["bad", "same"], 1, 50, 0, worlds=5) == 0


def test_near_look_uses_only_the_other_sites():
    d = inputs(shares(d2=0.5))
    assert d.loc[("A", DAYS[4]), "near_share"] == 0
    assert d.loc[("B", DAYS[4]), "near_share"] == pytest.approx(0.5)


def test_no_aqua_is_marked_as_unseen():
    d = inputs()
    assert (d.aqua_seen == 0).all() and (d.aqua_age == LAG + MAX_AGE).all()


def test_referee_uses_only_clear_sentinel_mornings():
    p = pd.DataFrame({"site_id": ["A", "B"], "date": DAYS[:2], "y": [0.0, np.nan], "m": [0.1, 0.9]})
    s = pd.DataFrame({"site_id": ["A", "B"], "date": ["2016-05-01", "2016-05-02"], "valid_fraction": [0.3, 1.0], "snow_share": [0.9, 0.2]})
    r = round3.referee(p, s)
    assert r.site_id.tolist() == ["B"] and r.y.tolist() == [1]
