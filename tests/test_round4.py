import numpy as np
import pandas as pd
import pytest

from maloti import round4, round5, round6
from maloti.protocol import load_protocol
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")
SITES = pd.DataFrame({"site_id": ["A", "B", "C"], "latitude": [-29.0, -29.1, -29.2], "longitude": [29.0, 29.0, 29.0], "elevation_m": [2600.0, 2800.0, 3000.0]})


def frames(winters, seed=0):
    """Snow has a high raw index, cloud a middling one, bare ground a negative one."""
    rng = np.random.default_rng(seed)
    f = pd.concat([pd.DataFrame({"date": np.repeat(pd.date_range(f"{w}-05-01", periods=100), 3), "site_id": list("ABC") * 100}) for w in winters], ignore_index=True)
    kind = rng.integers(0, 3, len(f))
    raw = np.choose(kind, [0.3, -0.3, 0.9]) + rng.normal(0, 0.02, len(f))
    day = f.assign(rt_mean=raw)
    s = f.assign(valid_fraction=np.where(kind == 0, 0.1, 1.0), snow_share=np.where(kind == 2, 0.9, 0.0))
    return day, s


def test_reader_tells_snow_from_cloud_and_never_reads_a_winter_it_saw():
    day, s = frames([2016, 2021, 2022, 2023])
    r = round4.Readers(day, s[s.date.dt.year >= 2021], PROTO)
    got = r.read(2022).merge(round4.seen_by(s), on=round4.KEY)
    assert set(r._done) == {frozenset({2022}), frozenset({2021, 2022}), frozenset({2022, 2023})}
    assert (got.y.isna() == (got.kind == round4.CLOUDY)).mean() > 0.99
    clear = got[got.kind != round4.CLOUDY]
    assert ((clear.y == 1) == (clear.kind == round4.SNOW)).mean() > 0.99


def test_looks_respect_the_delay_and_skip_cloud():
    days = pd.date_range("2016-05-01", periods=8)
    read = pd.DataFrame({"date": np.repeat(days, 3), "site_id": list("ABC") * 8, "snow": 0.0, "y": 0.0})
    a = read.site_id == "A"
    read.loc[a & (read.date == days[2]), ["snow", "y"]] = 0.9, 1
    read.loc[a & (read.date == days[3]), ["snow", "y"]] = 0.8, np.nan
    got = round4.looks(read, SITES, 2, 5).set_index(["site_id", "date"])
    assert got.read_snow["A", days[3]] == 0
    assert got.read_snow["A", days[4]] == 0.9 and got.read_age["A", days[4]] == 2
    assert got.read_snow["A", days[5]] == 0.9 and got.read_age["A", days[5]] == 3
    assert got.read_snow["A", days[6]] == 0
    assert got.near_read["B", days[4]] > got.near_read["C", days[4]] > 0
    assert got.read_age["A", days[0]] == 7


def test_test_winters_are_refused():
    f = pd.DataFrame({"site_id": ["A"], "date": ["2025-06-01"], "valid_fraction": [1.0]})
    with pytest.raises(ContractError):
        round4.measured(f, f, f, f, 2025)


def test_shift_raises_chances_that_run_low():
    rng = np.random.default_rng(1)
    day, _ = frames([2021, 2022, 2023])
    truth = rng.uniform(0.02, 0.9, len(day))
    y = rng.random(len(day)) < truth
    p = day[round4.KEY].assign(winter=day.date.dt.year, y=np.nan, m=truth / 2)
    s = day[round4.KEY].assign(valid_fraction=1.0, snow_share=np.where(y, 0.5, 0.0))
    out = round4.shifted(p, "m", s)
    assert abs(out.mean() - y.mean()) < 0.03 < abs(p.m.mean() - y.mean())


def test_round5_keeps_the_amount_its_melt_and_the_reading_before():
    days = pd.date_range("2016-05-01", periods=9)
    read = pd.DataFrame({"date": np.repeat(days, 3), "site_id": list("ABC") * 9, "amount": 0.0, "y": 0.0})
    a = read.site_id == "A"
    read.loc[a & (read.date == days[1]), ["amount", "y"]] = 0.8, 1
    read.loc[a & (read.date == days[2]), ["amount", "y"]] = 0.9, np.nan  # cloudy, so never used
    read.loc[a & (read.date == days[3]), ["amount", "y"]] = 0.4, 1
    names = ("snow_24h_mm", "snow_last_6h_mm", "thaw_24h", "thaw_last_6h")
    weather = read[["date", "site_id"]].assign(**{f"{h}_{c}": 1.0 if c == "thaw_24h" else 0.0 for h in ("site", "grid") for c in names})
    got = round5.left(read, weather, SITES, 2, 5).set_index(["site_id", "date"]).loc["A"]
    assert got.amount[days[3]] == 0.8 and got.amount[days[4]] == 0.8  # day 2 was cloudy
    assert got.amount[days[5]] == 0.4 and got.amount_before[days[5]] == 0.8 and got.age_before[days[5]] == 4
    assert got.melt_thaw[days[5]] == 2  # the two runs issued since the reading
    assert got.amount_left[days[5]] == pytest.approx(0.4 * np.exp(-2 / 5))


def test_round6_days_are_never_newer_than_the_delay_allows():
    days = pd.date_range("2016-05-01", periods=8)
    read = pd.DataFrame({"date": np.repeat(days, 3), "site_id": list("ABC") * 8, "cloud": 0.0, "snow": np.repeat(np.arange(8) / 10, 3), "amount": 0.0})
    got = round6.daily(read, 2).set_index(["site_id", "date"]).loc["B"]
    assert got.day0_snow[days[6]] == pytest.approx(0.4) and got.day4_snow[days[6]] == pytest.approx(0.0)
    assert np.isnan(got.day0_snow[days[1]])
