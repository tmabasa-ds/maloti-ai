import pandas as pd

from maloti import reported


def rows(*r):
    return pd.DataFrame(r, columns=["first", "last", "place", "latitude", "longitude"]).assign(first=lambda x: pd.to_datetime(x["first"]), last=lambda x: pd.to_datetime(x["last"]))


def test_neighbouring_days_are_one_storm():
    s = reported.storms(rows(("2010-06-01", "2010-06-03", "a", -29, 29), ("2010-06-04", "2010-06-04", "b", -29, 29), ("2010-06-02", "2010-06-02", "b", -29, 29), ("2010-06-06", "2010-06-06", "a", -29, 29)))
    assert s[0] == s[1] == s[2] != s[3]


def test_snow_day_is_matched_to_the_forecast_issued_that_day():
    days = pd.DataFrame({"site_id": "s", "date": pd.date_range("2010-06-01", "2010-06-30"), "m": 0.0})
    days.loc[days.date == "2010-06-11", "m"] = 0.9  # issued 00 UTC on the 10th
    sites = pd.DataFrame({"site_id": ["s"], "latitude": [-29.0], "longitude": [29.0]})
    for day, top in (("2010-06-10", True), ("2010-06-11", False)):
        r = rows((day, day, "a", -29.0, 29.0))
        b = reported.best(r, reported.storms(r), reported.areas(r, days, sites, ["m"]), ["m"])
        assert (b.m.iloc[0] == 1) == top
    far = rows(("2010-06-10", "2010-06-10", "a", -20.0, 29.0))
    assert reported.areas(far, days, sites, ["m"]) == {}
