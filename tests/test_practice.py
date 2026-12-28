"""NOAA forecast reading, mountain features and the development scoring."""
import json

import numpy as np
import pandas as pd
import pytest

from maloti import mountain, practice
from maloti.providers import gefs
from maloti.schemas import ContractError

INDEX = """1:0:d=2016081000:APCP:surface:0-3 hour acc fcst:ENS=low-res ctl
2:100:d=2016081000:APCP:surface:0-6 hour acc fcst:ENS=low-res ctl
3:250:d=2016081000:APCP:surface:6-9 hour acc fcst:ENS=low-res ctl"""


def fake_season(path, year=2016, days=20, precip=0.0, temp_c=5.0):
    runs = pd.date_range(f"{year}-04-30", periods=days)
    n = {k: (days, 1 if k == "wind" else 5, p, len(gefs.LATS), len(gefs.LONS)) for k, p in gefs.SHAPES.items()}
    vals = {"precip": precip, "temp": temp_c + 273.15, "tmin": temp_c + 272.15, "hum": 0.004, "swe": 0.0, "wind": 3.0}
    data = {k: gefs._pack(k, np.full(s, vals[k]), "specific") for k, s in n.items()}
    meta = dict(source="reforecast", hum_kind="specific", runs=[f"{r:%Y-%m-%d}" for r in runs])
    np.savez_compressed(path, meta=json.dumps(meta), **data)
    return path


@pytest.fixture
def two_sites():
    return pd.DataFrame({"site_id": ["LOW", "HIGH"], "latitude": [-29.1, -29.1], "longitude": [29.0, 29.0], "elevation_m": [2000.0, 3200.0]})


def test_index_gives_byte_ranges():
    rows = gefs.parse_index(INDEX)
    assert rows[1][:2] == (100, 249) and rows[-1][1] is None
    assert gefs.wanted("p01")[rows[1][2:]] == ("precip", 0)
    assert rows[0][2:] not in gefs.wanted("p01")  # 0-3 h is inside 0-6 h and must not be counted twice


def test_only_the_control_member_carries_wind():
    assert any(v[0] == "u" for v in gefs.wanted("c00").values())
    assert not any(v[0] == "u" for v in gefs.wanted("p02").values())


def test_winter_2020_is_refused():
    with pytest.raises(ValueError, match="2020"):
        gefs.archive_for(2020)


def test_a_missing_field_stops_the_download(monkeypatch):
    monkeypatch.setattr(gefs, "_get", lambda url, *a: INDEX.encode() if url.endswith(".idx") else b"x" * 1000)
    monkeypatch.setattr(gefs, "crop", lambda m: np.zeros((len(gefs.LATS), len(gefs.LONS))))
    with pytest.raises(ValueError, match="no imputation"):
        gefs.fetch_member(pd.Timestamp("2016-08-10"), "p01")


def test_interpolation_weights_sum_to_one_and_hit_grid_points(two_sites):
    s = pd.concat([two_sites, pd.DataFrame({"site_id": ["G"], "latitude": [-29.0], "longitude": [28.5], "elevation_m": [2500.0]})], ignore_index=True)
    w = mountain.bilinear(s)
    assert w.sum(axis=(1, 2)) == pytest.approx(1)
    assert w[2, list(gefs.LATS).index(-29.0), list(gefs.LONS).index(28.5)] == pytest.approx(1)


def test_same_storm_is_snow_on_the_ridge_and_rain_below(tmp_path, two_sites):
    oro = np.full((len(gefs.LATS), len(gefs.LONS)), 2400.0)
    f = mountain.season_features(fake_season(tmp_path / "gefs_2016.npz", precip=2.0, temp_c=3.0), two_sites, oro)
    low, high = f[f.site_id == "LOW"], f[f.site_id == "HIGH"]
    assert (high.site_snow_mm > 5).all() and (low.site_snow_mm < 0.2 * 10).all()
    assert np.allclose(low.grid_snow_mm.to_numpy(), high.grid_snow_mm.to_numpy())  # the model's own ground cannot tell them apart
    assert high.site_pack_mm.is_monotonic_increasing
    assert f.date.min() == pd.Timestamp("2016-05-01")


def test_features_match_when_the_site_sits_on_the_model_ground(tmp_path, two_sites):
    s = two_sites.assign(elevation_m=2400.0)
    f = mountain.season_features(fake_season(tmp_path / "gefs_2016.npz", precip=1.0), s, np.full((len(gefs.LATS), len(gefs.LONS)), 2400.0))
    for k in mountain.FEATURES:
        assert np.allclose(f[f"grid_{k}"], f[f"site_{k}"]), k


def test_snowpack_builds_melts_and_never_goes_negative():
    snow, melt, none = np.array([[10.0], [0], [0], [0]]), np.array([[0.0], [4], [4], [4]]), np.zeros((4, 1))
    assert mountain.snowpack(snow, melt, none, none).ravel().tolist() == [10, 6, 2, 0]


def test_wet_bulb_is_near_published_example():
    assert mountain.wet_bulb_c(20.0, 50.0) == pytest.approx(13.7, abs=0.1)  # Stull (2011)


def predictions(better, winters=12, seed=0):
    rng = np.random.default_rng(seed)
    dates = [d for y in range(2000, 2000 + winters) for d in pd.date_range(f"{y}-05-01", f"{y}-09-30")]
    p = pd.DataFrame({"date": np.repeat(dates, 10), "site_id": np.tile(range(10), len(dates))})
    truth = rng.beta(0.3, 3, len(p))
    p["y"] = (rng.random(len(p)) < truth).astype(int)
    p["winter"] = p.date.dt.year
    p["a"] = p.y.mean()
    p["m"] = truth if better else p.a + rng.normal(0, 0.001, len(p))
    return p


def test_a_real_gain_is_clear_and_no_gain_is_not():
    good, null = (practice.compare(predictions(b), "m", "a", 500, 1) for b in (True, False))
    assert good["skill_95pct"][0] > 0 and good["winters_better"] == 12
    assert null["skill_95pct"][0] < 0.001


def test_power_grows_with_test_winters():
    out = practice.power(predictions(True), "m", "a", (1, 4), 200, 1, worlds=30)
    assert out[1]["clear_yes"] >= out[0]["clear_yes"] and out[1]["median_events"] > out[0]["median_events"]


def test_spells_group_nearby_dates():
    p = pd.DataFrame({"date": pd.to_datetime(["2001-06-01", "2001-06-03", "2001-07-01", "2002-06-01"]), "y": [1, 1, 1, 0]})
    p["winter"] = p.date.dt.year
    assert practice.spells(p).to_dict() == {2001: 2, 2002: 0}


def test_sealed_winters_are_refused(proto):
    obs = pd.DataFrame({"site_id": ["A"], "date": ["2025-06-01"], "valid_fraction": [1.0], "snow_pixel_share": [0.0], "ndsi_threshold": [0.4]})
    with pytest.raises(ContractError, match="Sealed"):
        practice.table(pd.DataFrame({"site_id": ["A"]}), obs, pd.DataFrame({"date": pd.to_datetime(["2024-06-01"])}), proto)


def test_recent_snow_fades_but_is_remembered():
    m = mountain.memory(np.array([[10.0], [0], [0], [0]]), np.zeros((4, 1)), 3).ravel()
    assert m[0] == 10 and m[3] == pytest.approx(10 * np.exp(-1))


def test_a_granule_listed_twice_counts_once():
    from types import SimpleNamespace as N

    from scripts.data.modis_labels_pc import one_per_tile
    item = lambda v, t: N(id=f"MOD10A1.A2022121.h20v{v}.061.{t}", properties={"modis:horizontal-tile": 20, "modis:vertical-tile": v})  # noqa: E731
    kept = one_per_tile([item(11, "2022130"), item(11, "2022123"), item(12, "2022123")])
    assert sorted(i.id[-7:] for i in kept) == ["2022123", "2022130"]


def test_the_last_look_never_includes_the_run_day_or_later():
    days = pd.date_range("2010-05-01", periods=10)
    y = [0, 0, 0, 1, 0, np.nan, np.nan, 0, 0, 0]
    obs = pd.concat([pd.DataFrame({"site_id": s, "date": days, "y": y, "share": [v * 0.4 if v == v else 0.9 for v in y]}) for s in ("A", "B")])
    p = practice.looks(obs, 2, 7).set_index(["site_id", "date"]).loc["A"]
    assert p.look_share["2010-05-05"] == 0  # snow seen on the 4th is only usable from the 6th
    assert p.look_share["2010-05-06"] == pytest.approx(0.4) and p.region_snowy["2010-05-06"] == 1
    assert p.look_share["2010-05-09"] == 0 and p.persist_age_days["2010-05-09"] == 4  # cloudy days repeat the last clear look, with its age


def test_a_run_with_a_file_absent_at_noaa_is_kept_for_the_snowpack_but_never_scored(tmp_path, two_sites):
    path = fake_season(tmp_path / "gefs_2006.npz", year=2006, precip=2.0, temp_c=-3.0)
    with np.load(path) as z:
        meta, data = json.loads(str(z["meta"])), {k: z[k] for k in gefs.SHAPES}
    np.savez_compressed(path, meta=json.dumps(meta | {"incomplete_runs": ["2006-05-03"]}), **data)
    f = mountain.season_features(path, two_sites, np.full((len(gefs.LATS), len(gefs.LONS)), 2400.0))
    assert pd.Timestamp("2006-05-04") not in set(f.date) and len(f) == 19 * 2
    assert f[f.site_id == "HIGH"].site_pack_mm.iloc[-1] == pytest.approx(8 * 20 + 2)
