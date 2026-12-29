import numpy as np
import pandas as pd

from maloti import review
from maloti.protocol import load_protocol

PROTO = load_protocol("protocol/protocol.json")


def scored(winters=4, days=60, sites=10, seed=0):
    rng = np.random.default_rng(seed)
    f = pd.concat([pd.DataFrame({"winter": 2000 + w, "date": np.repeat(pd.date_range(f"{2000 + w}-06-01", periods=days), sites)}) for w in range(winters)], ignore_index=True)
    snow_day = rng.random(winters * days) < 0.1
    f["y"] = np.repeat(snow_day, sites).astype(int)
    return f.assign(rival=0.1, good=np.where(f.y == 1, 0.8, 0.02), same=0.1)


def test_ranges_hold_the_score_and_a_tie_stays_a_tie():
    p = scored()
    g = review.compare(p, "good", "rival", 500, 1)
    assert g["skill_95pct"][0] <= g["skill"] <= g["skill_95pct"][1]
    assert g["skill"] > 0.5 and g["winters_better"] == g["winters"] == 4 and g["days"] == 240
    assert review.compare(p, "same", "rival", 500, 1)["skill"] == 0


def test_one_storm_on_many_sites_counts_as_one_day():
    p = scored()
    wide = pd.concat([p] * 5, ignore_index=True)  # five times the sites, no new weather
    assert np.allclose(review.compare(p, "good", "rival", 500, 1)["skill_95pct"], review.compare(wide, "good", "rival", 500, 1)["skill_95pct"])


def test_calls_count_hits_and_false_alarms():
    p = pd.DataFrame({"y": [1, 1, 0, 0], "m": [0.9, 0.2, 0.6, 0.1]})
    assert review.calls(p, "m") == {"called": 2, "right": 0.5, "caught": 0.5}


def test_the_tougher_rival_sees_no_satellite():
    cols = review.RIVAL_COLUMNS[review.TERRAIN_RIVAL]
    assert "elevation_m" in cols and len(cols) == len(set(cols))
    assert not [c for c in cols if c.startswith(("look", "persist", "read_", "amount", "near", "alike", "aqua", "wide", "region", "day"))]


def test_a_late_image_changes_only_the_delay():
    plan = review.late(PROTO, 1)
    assert plan.image_lag_days(1) == PROTO.image_lag_days(1) + 1
    assert PROTO.image_lag_days(1) == 2 and plan["endpoint"] == PROTO["endpoint"]
