"""The comparison of AI, NOAA and ECMWF forecasts: decoding, snow at height, fair folds, sealed winters."""
import json
import zlib

import numpy as np
import pandas as pd
import pytest

from maloti import ai_weather as aw
from maloti import mountain, snowfall
from maloti.protocol import load_protocol
from maloti.providers import ai_weather as archive
from maloti.providers import gefs
from maloti.schemas import ContractError


@pytest.fixture
def sites():
    return pd.DataFrame({"site_id": ["low", "high"], "latitude": [-29.4, -29.6], "longitude": [28.6, 28.9], "elevation_m": [2000.0, 3000.0]})


def write(path, year=2022, source="gfs", temp=None, precip=None, absent=()):
    runs = pd.date_range(f"{year}-04-30", periods=4)
    shape = (4, 5, len(gefs.LATS), len(gefs.LONS))
    np.savez(path, meta=json.dumps({"source": source, "runs": [f"{r:%Y-%m-%d}" for r in runs], "absent": list(absent)}),
             temp=np.full(shape, 273.15 if temp is None else temp, "float32"), precip=np.full(shape, 1.0 if precip is None else precip, "float32"))
    return path


def test_unshuffle_reverses_the_netcdf_packing():
    a = np.arange(12, dtype="<f4").reshape(3, 4)
    packed = zlib.compress(np.frombuffer(a.tobytes(), np.uint8).reshape(-1, 4).T.tobytes())
    assert np.array_equal(archive.unshuffle(packed, (3, 4)), a)


@pytest.mark.parametrize("codec", ["lz4", "zstd"])
def test_reading_part_of_a_blosc_chunk_matches_the_whole(monkeypatch, codec):
    numcodecs = pytest.importorskip("numcodecs")
    a = np.random.default_rng(0).normal(size=300_000).round(1).astype("<f4")
    body = numcodecs.Blosc(cname=codec, clevel=5, shuffle=1).encode(a)
    monkeypatch.setattr(gefs, "_get", lambda url, first=0, last=None, attempts=6: bytes(body[first:None if last is None else last + 1]))
    for first, n in ((0, 10), (131_000, 500), (299_000, 1000)):
        assert np.array_equal(archive.blosc_part("x", first, n), a[first:first + n])


def test_sealed_and_uncovered_winters_are_refused(tmp_path):
    for y in (2025, 2026, 2020):
        with pytest.raises(ValueError):
            archive.allowed(y, "graphcast_gfs")
    with pytest.raises(ContractError):
        aw.load(write(tmp_path / "gfs_2025.npz", 2025))


def test_snow_uses_the_real_height_and_absent_days_stay_missing(tmp_path, sites):
    f = aw.load(write(tmp_path / "gfs_2022.npz", temp=273.15 + 6.5, absent=["2022-05-01"]))
    ground = np.full((len(gefs.LATS), len(gefs.LONS)), 2000.0)
    t = aw.to_sites(f, ground, sites).set_index(["date", "site_id"])
    day = pd.Timestamp("2022-05-01")
    assert t.snow_mm[day, "low"] == pytest.approx(0)
    assert t.snow_mm[day, "high"] == pytest.approx(5, abs=1e-4)  # 6.5 K colder a kilometre up: all five periods fall as snow
    assert np.isnan(t.snow_mm[day + pd.Timedelta(days=1), "high"]) and np.isnan(t.pack_log[day + pd.Timedelta(days=1), "high"])
    assert t.pack_log.dropna().ge(0).all()


def test_the_right_ground_leaves_the_least_scatter():
    rng = np.random.default_rng(1)
    true = rng.uniform(1500, 2900, (len(gefs.LATS), len(gefs.LONS)))
    temp = 300 - mountain.LAPSE_K_PER_M * true + 0.4 * gefs.LATS[:, None]
    assert aw.scatter(temp[None], true) < 0.01 < aw.scatter(temp[None], true + rng.normal(0, 150, true.shape))


def test_graphcast_moisture_is_read_at_the_height_of_the_ground():
    p = np.array(archive.LEVELS, float)
    q = np.broadcast_to((p / 1e5)[None, None, None, :, None, None], (1, 1, 5, 4, 1, 1))
    ground = np.array([[2500.0]])
    e = aw.vapour({"precip": np.zeros((1, 1, 5, 1, 1)), "q": q}, ground)
    at = mountain.pressure_hpa(2500.0)
    assert e[0, 0, 0, 0, 0] == pytest.approx(at / 1e5 * at / (0.622 + 0.378 * at / 1e5))


@pytest.mark.parametrize("by", ["winter", "month"])
def test_a_scored_group_never_fits_its_own_curve(by):
    proto = load_protocol("protocol/protocol.json")
    days = pd.date_range("2022-05-01", "2022-09-30").append(pd.date_range("2023-05-01", "2023-09-30"))
    rng = np.random.default_rng(2)
    snow = rng.exponential(1, len(days))
    d = pd.DataFrame({"site_id": "a", "date": days, "x_snow_mm": snow, "x_snow_log": np.log1p(snow), "winter": days.year})
    looks = pd.DataFrame({"site_id": "a", "date": days, "amount": np.where(np.arange(len(days)) % 2, snow > 1.5, 0).astype(float)}).assign(snow=lambda v: v.amount > 0)
    w = snowfall.windows(looks, 7)
    first = aw.held_out(d, w, w, {"x": ["x_snow_log"]}, proto, by)
    group = (lambda s: s.dt.year == 2023) if by == "winter" else (lambda s: s.dt.month == 7)
    changed = w.assign(fell=np.where(group(w.closed), 1 - w.fell, w.fell))
    again = aw.held_out(d, changed, w, {"x": ["x_snow_log"]}, proto, by)
    same = group(first.closed)
    assert np.allclose(first.x[same], again.x[same]) and not np.allclose(first.x[~same], again.x[~same])
