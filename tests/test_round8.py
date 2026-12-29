import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import round4, round7, round8
from maloti.protocol import load_protocol
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")
SITES = pd.DataFrame({"site_id": ["A", "B", "C"], "latitude": [-29.0, -29.1, -29.2], "longitude": [29.0, 29.0, 29.0], "elevation_m": [2600.0, 2800.0, 3000.0]})


def script(name):
    spec = importlib.util.spec_from_file_location(name, Path("scripts/data") / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def passes(winters, seed=0):
    """Two satellites a day. Snow has a high index, cloud a middling one, bare ground a negative one."""
    rng = np.random.default_rng(seed)
    f = pd.concat([pd.DataFrame({"date": np.repeat(pd.date_range(f"{w}-05-01", periods=100), 3).astype(str), "site_id": list("ABC") * 100}) for w in winters], ignore_index=True)
    kind = rng.integers(0, 3, len(f))
    s = f.assign(valid_fraction=np.where(kind == 0, 0.1, 1.0), snow_share=np.where(kind == 2, 0.9, 0.0))
    p = pd.concat([f.assign(sat=b, pass_utc="1130", angle=10.0, nd_mean=np.choose(kind, [0.3, -0.3, 0.9]) + rng.normal(0, 0.02, len(f))) for b in ("n20", "n21")], ignore_index=True)
    return p, s, kind


def test_the_live_model_uses_nothing_that_only_modis_can_give():
    assert not set(round8.EYES) & set(round8.MODIS_MAPS)
    assert set(round8.EYES) | set(round8.MODIS_MAPS) == set(round7.CANDIDATES["alike"])
    assert not [c for c in round8.EYES if c.startswith(("aqua", "wide", "look", "persist"))]
    assert not [c for c in round8.SATELLITE if c.startswith(("site_", "grid_", "slope", "aspect", "melt"))]


def test_viirs_reader_tells_snow_from_cloud_and_leaves_days_without_a_pass_empty():
    p, s, _ = passes([2022, 2023])
    r = round8.ViirsReader(p, s, PROTO)
    assert "sat" not in r.inputs and "snow_share" not in r.inputs
    got = r.read(2023)
    assert len(got) == 3 * 153 and got[got.date > "2023-08-10"].cloud.isna().all() and got[got.date > "2023-08-10"].y.isna().all()
    f = round8.found(got[got.cloud.notna()], s)
    assert f["snowy_read_as_snow"] > 0.95 and f["bare_read_as_snow"] < 0.02


def test_viirs_reader_never_learns_from_the_winter_it_reads():
    p, s, _ = passes([2022, 2023])
    a = round8.ViirsReader(p, s, PROTO).read(2023)
    lies = s.assign(snow_share=np.where(s.date.str[:4] == "2023", 0.9 - s.snow_share, s.snow_share))
    pd.testing.assert_frame_equal(a, round8.ViirsReader(p, lies, PROTO).read(2023))


def test_lessons_from_modis_count_less_and_never_come_from_the_winter_read():
    p, s, kind = passes([2022, 2023])
    few = s[s.date.str[8:] == "01"]
    m = s.assign(date=pd.to_datetime(s.date), cloud=0.1, amount=s.snow_share, y=np.where(kind == 0, np.nan, kind == 2).astype(float))
    r = round8.ViirsReader(p, few, PROTO, m)
    assert len(r.taught) == len(p) and set(r.taught.weight) == {1.0, round8.MODIS_WEIGHT}
    assert (r.taught.weight == 1).sum() == 2 * len(few)
    a = r.read(2023)
    wrong = m.assign(y=np.where(m.date.dt.year == 2023, 1 - m.y, m.y))
    pd.testing.assert_frame_equal(a, round8.ViirsReader(p, few, PROTO, wrong).read(2023))


def test_viirs_test_winters_are_refused():
    p, s, _ = passes([2022])
    with pytest.raises(ContractError):
        round8.ViirsReader(p.assign(date="2025-06-01"), s, PROTO)
    for name, extra in (("viirs_raw", ["--sat", "n20", "--month", "2025-06"]), ("gefs_later", ["--year", "2025", "--early", "none"])):
        with pytest.raises(SystemExit):
            script(name).main([*extra, "--out", "none"])


def test_viirs_passes_are_found_when_the_satellite_is_overhead():
    v = script("viirs_raw")
    # overhead at 29.5 S, 28.5 E, flying north, at second 3600: one orbit later it is 25 degrees further west, out of reach
    u = np.arcsin(np.sin(np.radians(-29.5)) / np.sin(v.TILT))
    when, km = v.nearest((3600.0, u, 28.5), 0.0, -29.5, 28.5)
    assert len(when) == 1 and abs(when[0] - 3600) < 5 and km[0] < 20
    assert v.began("20230615_t1206596") == pd.Timestamp("2023-06-15 12:06:59.6")


def test_viirs_summary_ignores_pixels_without_a_measurement():
    v = script("viirs_raw")
    n = np.full(20, np.nan)
    g = v.describe({"r1": np.r_[np.full(10, 0.8), n[:10]], "r2": np.full(20, 0.7), "r3": np.r_[np.full(10, 0.1), n[:10]], "t4": np.full(20, 280.0), "t5": np.full(20, 270.0)}, 12.0)
    assert g["n"] == 20 and g["has"] == 0.5 and g["nd_mean"] == pytest.approx(0.7 / 0.9) and g["t45"] == 10 and g["bright_snow"] == 1


def test_network_survives_cloudy_days_and_never_looks_past_the_image_day():
    torch = pytest.importorskip("torch")
    from maloti import storm

    torch.set_num_threads(1)
    days = pd.date_range("2016-05-01", periods=40)
    base = pd.DataFrame({"date": np.repeat(days, 3), "site_id": list("ABC") * 40})
    rng = np.random.default_rng(0)
    table = base.assign(y=rng.integers(0, 2, 120).astype(float), **{c: rng.normal(size=120) for c in storm.COLUMNS})
    read = base.assign(**{c: rng.random(120) for c in storm.READING})
    weather = base.assign(**{c: rng.normal(size=120) for c in storm.WEATHER})
    d = storm.arrays(table, read, weather, SITES, 2)
    late, later = base.date >= days[29], base.date >= days[30]
    e = storm.arrays(table, read.where(~late, other=read.assign(cloud=9.0, snow=9.0, amount=9.0)), weather.where(~later, other=weather.assign(**{c: 9.0 for c in storm.WEATHER})), SITES, 2)
    assert np.array_equal(d["past"][:31], e["past"][:31], equal_nan=True) and not np.array_equal(d["past"][31], e["past"][31], equal_nan=True)
    d["y"] = np.where(np.arange(40)[:, None] >= 35, d["y"], np.nan)  # most batches hold no clear morning at all
    m = storm.Storm(SITES, 0, storm.SETTINGS | {"batch": 2, "passes": 2}).fit(d, np.arange(40))
    c = m.chances(d, np.arange(40))
    assert np.isfinite(c).all() and c.shape == (40, 3)
    f = storm.long(c, d, np.arange(40), SITES, "storm")
    assert f[round4.KEY].equals(base[round4.KEY].assign(date=f.date)) and f.storm.iloc[4] == c[1, 1]


