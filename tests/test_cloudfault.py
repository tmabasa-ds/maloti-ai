import numpy as np
import pandas as pd

from maloti import cloudfault as cf


def _sites():
    return pd.DataFrame({"site_id": ["a", "b"], "latitude": [31.0, 31.1], "longitude": [-7.0, -7.0], "elevation_m": [2500.0, 2600.0]})


def _weather(days):
    w = pd.DataFrame([{"site_id": s, "date": d} for d in days for s in ("a", "b")])
    return w.assign(site_snow_24h_mm=1.0, site_snow_last_6h_mm=0.0, site_thaw_24h=0.5, site_thaw_last_6h=0.0)


def test_looks_never_use_the_day_before_or_later():
    days = pd.date_range("2010-11-05", "2010-12-20")
    rng = np.random.default_rng(0)
    rec = pd.DataFrame([{"site_id": s, "date": d, "share": rng.random()} for d in days for s in ("a", "b")])
    year = lambda d: pd.to_datetime(d).dt.year  # noqa: E731
    target = days[20]

    def at(r):
        t = cf.looks(r, _weather(days), _sites(), year)
        return t[t.date == target].reset_index(drop=True)
    base = at(rec)
    pd.testing.assert_frame_equal(base, at(rec.assign(share=rec.share.where(rec.date < target - pd.Timedelta(days=1), 0.123))))
    changed = at(rec.assign(share=rec.share.where(rec.date != target - pd.Timedelta(days=2), 0.123)))
    assert not np.allclose(base.share, changed.share)


def test_blank_removes_exactly_what_nasa_did_not_report():
    full = pd.DataFrame({"site_id": ["a", "a", "b"], "date": pd.to_datetime(["2010-11-01", "2010-11-02", "2010-11-01"]), "y": [1.0, 1.0, 0.0], "share": [0.9, 0.8, 0.0]})
    nasa = pd.DataFrame({"site_id": ["a", "b"], "date": pd.to_datetime(["2010-11-01", "2010-11-01"]), "y": [np.nan, 0.0]})
    out = cf.blank(full, nasa)
    assert out.y.isna().tolist() == [True, True, False]
    assert out.share.isna().tolist() == [True, True, False]


def test_map_record_prefers_terra_and_fills_from_aqua():
    t = pd.DataFrame({"site_id": ["a", "b"], "date": ["2010-11-01"] * 2, "valid_fraction": [1.0, 0.2], "snow_pixel_share_ndsi10": [0.0, 0.1]})
    a = pd.DataFrame({"site_id": ["a", "b"], "date": ["2010-11-01"] * 2, "valid_fraction": [1.0, 0.8], "snow_pixel_share_ndsi10": [1.0, 0.4]})
    out = cf.map_record(t, a).set_index("site_id")
    assert out.y.to_dict() == {"a": 0.0, "b": 1.0}
    assert out.share["b"] == 0.5
