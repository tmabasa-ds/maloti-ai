import numpy as np
import pandas as pd
import pytest

from maloti import snowfall
from maloti.protocol import load_protocol
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")


def looks(rows):
    return pd.DataFrame(rows, columns=["site_id", "date", "amount", "snow"]).assign(date=lambda x: pd.to_datetime(x.date))


def test_windows_follow_the_written_rule():
    w = snowfall.windows(looks([("a", "2010-06-01", 0.0, False), ("a", "2010-06-04", 0.4, True), ("a", "2010-06-05", 0.6, True), ("a", "2010-06-08", 0.0, False),
                                ("a", "2010-06-09", 0.07, True), ("a", "2010-06-10", 0.01, False), ("a", "2010-06-20", 0.9, True), ("a", "2011-05-01", 0.9, True)]), 7)
    assert list(w.closed.dt.day) == [4, 9]  # not from snow, not over 7 days, not across winters
    assert list(w.fell) == [1, 0]  # a 7-point rise is not a snowfall
    assert list(w.days) == [3, 1]


def world(seed=0, winters=(2001, 2002, 2003, 2004), sites=12):
    """Snow falls on a day with a chance set by x. Looks are clear at random and snow lasts to the next look, then goes."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame([(f"s{i}", day, w) for w in winters for i in range(sites) for day in pd.date_range(f"{w}-05-01", f"{w}-09-30")], columns=["site_id", "date", "winter"])
    d["x"] = rng.normal(size=len(d))
    d["truth"] = 1 / (1 + np.exp(4 - 1.5 * d.x))
    d["fell_day"] = rng.random(len(d)) < d.truth
    d = d.sort_values(["site_id", "date"], ignore_index=True)
    rows = []
    for (s, w), g in d.groupby(["site_id", "winter"]):
        opened = g.date.iloc[0]
        for day, clear in zip(g.date.iloc[1:], rng.random(len(g) - 1) < 0.5, strict=True):
            if clear:
                inside = g[(g.date > opened) & (g.date <= day)]
                rows.append((s, w, opened, day, len(inside), 0.0, 0.0, int(inside.fell_day.any())))
                opened = day
    return d, pd.DataFrame(rows, columns=["site_id", "winter", "opened", "closed", "days", "before", "amount", "fell"])


@pytest.mark.parametrize("how", ["linear", "trees"])
def test_daily_chances_are_recovered_from_windows(how):
    d, w = world()
    at = np.flatnonzero(d.winter == 2004)
    p = snowfall.chances(d, w[w.winter < 2004], ["x"], (how,), PROTO, at)
    truth = d.truth.to_numpy()[at]
    assert abs(p.mean() / truth.mean() - 1) < 0.2
    assert np.corrcoef(p, truth)[0, 1] > 0.85


def test_a_scored_winter_cannot_train():
    d, w = world(winters=(2001, 2002))
    with pytest.raises(ContractError):
        snowfall.chances(d, w, ["x"], ("linear",), PROTO, np.flatnonzero(d.winter == 2002))


def test_window_chance_uses_exactly_its_days():
    d, w = world(winters=(2001,), sites=2)
    p = pd.DataFrame({"m": d.truth})
    s = snowfall.score_windows(w, d, p)
    one = s.iloc[5]
    inside = d[(d.site_id == one.site_id) & (d.date > one.opened) & (d.date <= one.closed)]
    assert one.m == pytest.approx(1 - np.prod(1 - inside.truth))
    assert len(snowfall.score_windows(w, d[d.date != one.closed].reset_index(drop=True), p[(d.date != one.closed).to_numpy()].reset_index(drop=True))) < len(s)


def test_no_input_comes_from_a_satellite():
    names = {c for v in (*snowfall.CANDIDATES.values(), *snowfall.RIVALS.values()) for c in v}
    assert not [c for c in names if any(k in c.split("_") for k in ("look", "persist", "read", "aqua", "alike", "amount", "region"))]
