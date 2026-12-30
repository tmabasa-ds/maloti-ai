from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import snowfall3 as s3
from maloti.protocol import load_protocol
from maloti.providers import upper
from maloti.schemas import ContractError
from tests.test_snowfall2 import made_up

ROOT = Path(__file__).parents[1]
PROTO = load_protocol(ROOT / "protocol" / "protocol.json")
SITES = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
GROUND = pd.read_csv(ROOT / "data" / "practice" / "gefs_orography.csv", index_col=0).to_numpy()


def layers(u=0.0, v=0.0, t=(12.0, 3.0, -13.0), q=(5e-3, 3e-3, 5e-4)):
    a = np.zeros((1, 5, 3, 5, 4, 4))
    for i, x in enumerate((np.array(t) + 273.15, (1500.0, 3100.0, 5800.0), q, (u, u, u), (v, v, v))):
        a[0, i] = np.array(x)[:, None, None, None]
    return a


def air(**k):
    return s3.air(layers(**k), pd.DatetimeIndex(["2010-06-01"]), SITES, GROUND)


def test_the_freezing_level_and_the_wet_bulb_are_where_physics_puts_them():
    a = air()
    assert (a.date == pd.Timestamp("2010-06-02")).all() and list(a.columns) == ["site_id", "date", *s3.AIR]
    freezing = SITES.elevation_m.to_numpy() - a.fl_margin.to_numpy()
    assert np.allclose(freezing, 3100 + 2700 * 3 / 16, atol=1)  # 3 C at 700 hPa and -13 C at 500 hPa
    assert (a.wb_free <= a.t_free + 1e-6).all() and (a.wbz_margin >= a.fl_margin - 1e-6).all()  # dry air cools as snow falls through it
    high, low = SITES.elevation_m.argmax(), SITES.elevation_m.argmin()
    assert a.t_free[high] < a.t_free[low] and air(q=(9e-3, 6e-3, 1e-3)).wb_free.mean() > a.wb_free.mean()


def test_wind_up_the_range_lifts_and_wind_down_it_does_not():
    east, west = air(u=-15.0), air(u=15.0)  # wind from the east climbs the escarpment
    assert np.allclose(east.lift7_wide, -west.lift7_wide) and np.allclose(air().lift7_wide, 0)
    assert (east.wetlift7_wide >= 0).all() and (np.minimum(east.wetlift7_wide, west.wetlift7_wide) == 0).all()
    assert (east.lift7_wide > 0).mean() != (west.lift7_wide > 0).mean()


def test_a_missing_run_stops_the_model():
    d = pd.DataFrame({"site_id": SITES.site_id, "date": pd.Timestamp("2010-06-02")})
    assert len(s3.with_air(d, air())) == len(SITES)
    with pytest.raises(ContractError):
        s3.with_air(d.assign(date=pd.Timestamp("2010-06-03")), air())


def snowy_places():
    """Half the places get snow on most wet days, the other half seldom, though the forecast is the same."""
    d, w, _ = made_up(sites=20)
    d = d.assign(elevation_m=1.0 + (d.site_id < "s10"), other=0.0)
    lucky = (w.site_id >= "s10") | (np.random.default_rng(1).random(len(w)) < 0.15)
    return d, w.assign(fell=w.fell * lucky)


def test_a_place_that_gets_more_snow_than_the_forecast_says_is_learned():
    d, w = snowy_places()
    m = s3.SiteSteps(["snow_log"], ["other"], PROTO).fit([d], w, {2001, 2002})
    at = d[(d.winter == 2003) & (d.snow_log > 0)]
    p = pd.Series(m.fell(at), index=at.site_id)
    assert p[p.index >= "s10"].mean() > p[p.index < "s10"].mean() + 0.1
    with pytest.raises(ContractError):
        m.fell(at.assign(site_id="elsewhere"))


def test_the_slope_of_the_loss_is_right():
    d, w = snowy_places()
    m = s3.SiteSteps(["snow_log", "elevation_m"], ["other"], PROTO, redraw=3)
    m.keep_loss = True
    m.fit([d], w, {2001})
    v = np.random.default_rng(0).normal(0, 0.3, 3 + 5 + 2 * 20)
    slope = m.loss(v)[1]
    for i in (0, 1, 3, 6, 9, 20, 47):
        step = np.eye(len(v))[i] * 1e-5
        assert slope[i] == pytest.approx((m.loss(v + step)[0] - m.loss(v - step)[0]) / 2e-5, rel=1e-4, abs=1e-3)


def test_test_winters_never_teach():
    d, w = snowy_places()
    with pytest.raises(ContractError):
        s3.SiteSteps(["snow_log"], [], PROTO).fit([d], w, {2024, 2025})


def test_odds_are_averaged():
    assert np.allclose(s3.odds_mean([np.array([0.2, 0.5]), np.array([0.8, 0.5])]), 0.5)
    assert s3.odds_mean([np.array([0.01]), np.array([0.5])])[0] < 0.255


def test_upper_air_is_kept_to_the_last_digit_that_matters():
    v = np.random.default_rng(0).normal(0, 1, (2, 5, 3, 5, 4, 4)) * np.array([5, 50, 1e-3, 9, 9])[None, :, None, None, None, None] + np.array([270, 3000, 5e-3, 0, 0])[None, :, None, None, None, None]
    v[0, 1, 0] = np.nan
    back = upper.unpack(upper.pack(v))
    assert np.isnan(back[0, 1, 0]).all() and np.nanmax(np.abs(back - v)[:, 0]) <= 0.0051 and np.nanmax(np.abs(back - v)[:, 2]) <= 5.1e-7


def test_reading_a_field_at_the_points():
    lat, lon = np.arange(90, -90.1, -0.5), np.arange(0, 360, 0.5)
    f = lat[:, None] * 2 + lon[None]
    want = upper.LATS[:, None] * 2 + upper.LONS[None]
    assert np.allclose(upper.at_points(f, 90, -0.5, 0, 0.5), want)
    assert np.allclose(upper.at_points(f[::-1], -90, 0.5, 0, 0.5), want)
    assert np.allclose(upper.at_points(np.roll(f, 360, axis=1), 90, -0.5, -180, 0.5), want)


def test_kept_files_cover_the_winters_without_a_hole():
    for folder, source, winters in (("practice", "noaa", (2000, 2019, 2024)), ("practice", "ecmwf", (2016, 2024)), ("blind", "noaa", (2025, 2026)), ("blind", "ecmwf", (2025, 2026))):
        for w in winters:
            v = upper.load(ROOT / "data" / folder / f"air_{source}.npz", w)
            assert v.shape == (153, 5, 3, 5, 4, 4) and not np.isnan(v[:, [0, 2, 3, 4]]).any()
            assert 230 < v[:, 0, 2].min() < v[:, 0, 0].max() < 310 and 0 <= v[:, 2].min() and v[:, 2].max() < 0.025
