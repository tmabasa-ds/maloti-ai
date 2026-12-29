from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import snowfall2 as s2
from maloti.protocol import load_protocol
from maloti.schemas import ContractError
from maloti.snowfall import days_of

PROTO = load_protocol(Path(__file__).parents[1] / "protocol" / "protocol.json")


def made_up(seed=0, sites=30):
    """Snow falls on wet days; what fell is gone at the closing look if it was warm in between."""
    rng, parts = np.random.default_rng(seed), []
    for y in (2001, 2002, 2003):
        days = pd.date_range(f"{y}-05-01", periods=100)
        for s in range(sites):
            parts.append(pd.DataFrame({"site_id": f"s{s:02d}", "date": days, "winter": y, "snow_log": np.where(rng.random(100) < 0.1, 2.0, 0.0), "melt_degree_days": rng.choice([0.0, 8.0], 100)}))
    d = s2.ready(pd.concat(parts, ignore_index=True))
    fell = (d.snow_log > 0) & (rng.random(len(d)) < 0.8)
    rows = []
    for (s, y), g in d.assign(f=fell).groupby(["site_id", "winter"]):
        f, m, day = g.f.to_numpy(), g["melt"].to_numpy(), g.date.to_numpy()
        for a in range(0, 96, 4):
            on = any(f[j] and m[j + 1:a + 4].sum() < 8 for j in range(a + 1, a + 4))
            rows.append((s, y, day[a], day[a + 3], 3, int(on)))
    return d, pd.DataFrame(rows, columns=["site_id", "winter", "opened", "closed", "days", "fell"]), fell


def test_it_tells_falling_from_lasting():
    d, w, _ = made_up()
    m = s2.TwoSteps(["snow_log"], PROTO).fit([d], w, {2001, 2002})
    p = m.fell(d[d.winter == 2003])
    wet = d[d.winter == 2003].snow_log > 0
    assert 0.65 < p[wet].mean() < 0.95 and p[~wet].mean() < 0.03  # 0.8 fell, though far fewer were still seen
    cold, warm = m.lasted(np.array([[1, 0, 1 / 7, 2.0], [1, np.log1p(8), 1 / 7, 2.0]]))
    assert cold > 0.8 and warm < 0.3


def test_the_slope_of_the_loss_is_right():
    d, w, _ = made_up(sites=4)
    t = s2.gather([d], w, ["snow_log"], {2001}, 0)
    b, g = s2.curves(t, t.x)
    fell, last = s2.expit(t.x @ b[1:] + b[0]), s2.expit(t.z @ g)
    seen = s2.snowfall.join(fell * last, t.which, len(t.fell))
    assert abs((t.weight * seen).sum() / t.fell.sum() - 1) < 0.1  # a maximum of the likelihood expects about what was seen


def test_the_day_itself_never_sees_later_warmth():
    d, w, _ = made_up(sites=2)
    _, row, which = days_of(w, d)
    warmer = d.assign(melt=d["melt"] + 5)
    m = s2.TwoSteps(["snow_log"], PROTO).fit([d], w, {2001})
    assert np.array_equal(m.fell(d), m.fell(warmer))
    z = s2.lasting(d, row, which)
    assert (z[np.r_[which[1:] != which[:-1], True], 1:3] == 0).all()  # nothing comes after the closing day


def test_windows_come_back_whole():
    d, w, _ = made_up(sites=2)
    m = s2.TwoSteps(["snow_log"], PROTO).fit([d], w, {2001})
    last = w[w.winter == 2003]
    t = s2.window_days(last, d, m, "a")
    p = s2.windows_from_days(t, {"a": ["a"], "twice": ["a", "a"]})
    assert len(p) == len(last) and np.allclose(p.a, p.twice)
    gone = t.copy()
    gone.loc[0, "a_fell"] = np.nan
    assert s2.windows_from_days(gone, {"a": ["a"]}).a.isna().sum() == 1


def test_test_winters_are_refused():
    d, w, _ = made_up(sites=2)
    with pytest.raises(ContractError):
        s2.TwoSteps(["snow_log"], PROTO).fit([d], w, {2001, 2025})
