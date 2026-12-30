"""Snow two to five days ahead: nothing later than the run may be used, and one day ahead must stay exactly as it was."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import ecmwf_rival, leads, mountain, round3
from maloti.providers import gefs

RUNS = pd.date_range("2024-04-30", periods=12)


@pytest.fixture
def sites():
    return pd.DataFrame({"site_id": ["a", "b"], "latitude": [-29.1, -29.6], "longitude": [28.3, 29.2], "elevation_m": [2900.0, 3200.0], "slope_deg": [5.0, 12.0],
                         "aspect_sin": [0.1, -0.4], "aspect_cos": [0.9, 0.2]})


def files(tmp_path, change=None):
    """Made-up near and far files. `change` = (run, first hour changed): that run is different from that hour on."""
    out = []
    for far in (False, True):
        rng, data = np.random.default_rng(5 + far), {}
        steps, swe = (gefs.FAR_STEPS, gefs.FAR_SWE_STEPS) if far else (gefs.STEPS, gefs.SWE_STEPS)
        for k, n in gefs.sizes(far).items():
            low, high = {"precip": (0, 600), "temp": (26500, 28300), "tmin": (26300, 27900), "hum": (26000, 27500), "swe": (0, 900), "wind": (0, 1500)}[k]
            v = rng.integers(low, high, (len(RUNS), 1 if k == "wind" else 5, n, len(gefs.LATS), len(gefs.LONS))).astype(np.uint16)
            if change:
                late = np.array(swe if k == "swe" else steps) >= change[1]
                v[change[0]][:, late] = low + 1
            data[k] = v
        meta = {"source": "operational", "incomplete_runs": [], "hum_kind": "dewpoint", "steps": steps, "runs": [f"{r:%Y-%m-%d}" for r in RUNS]}
        path = tmp_path / f"{'far' if far else 'near'}_{change}.npz"
        np.savez_compressed(path, meta=json.dumps(meta), **data)
        out.append(path)
    return out


@pytest.mark.parametrize("lead", leads.LEADS)
def test_a_chance_uses_its_own_run_up_to_the_target_morning_and_nothing_later(tmp_path, sites, lead):
    oro = np.full((len(gefs.LATS), len(gefs.LONS)), 2200.0)
    at = lambda f: mountain.season_features(f[0], sites, oro, lead, f[1]).set_index(["date", "site_id"]).drop(columns="source")  # noqa: E731
    plain, target = at(files(tmp_path)), RUNS[4] + pd.Timedelta(days=lead)
    later_hours = at(files(tmp_path, (4, 24 * lead + 12)))
    pd.testing.assert_frame_equal(plain, later_hours)
    later_run = at(files(tmp_path, (5, 0)))
    pd.testing.assert_frame_equal(plain.loc[:target], later_run.loc[:target])
    last_hours = at(files(tmp_path, (4, 24 * lead + 6)))
    assert (plain.loc[target, "site_snow_last_6h_mm"] != last_hours.loc[target, "site_snow_last_6h_mm"]).any()


def test_the_days_in_between_are_counted_once():
    per_day, age = np.array([[1.0], [10.0], [100.0], [1000.0], [10000.0]]), np.full((5, 1), 4.0)
    # Row 4, three days ahead: rows hold the runs of days -3 to 1; a look on day 0 is followed by the runs of days 0 and 1, then by the last run's own days
    mid = np.full((5, 1), 0.5)
    assert round3.since(per_day, mid, age, 3)[4, 0] == 10000 + 1000 + 0.5
    assert round3.since(per_day, mid, np.full((5, 1), 2.0), 1)[4, 0] == 10000 + 1000 + 100 * 0 + 0.5


@pytest.mark.parametrize("lead", [1, 3])
def test_ecmwf_rival_reads_the_days_before_from_the_same_run(sites, lead):
    rng = np.random.default_rng(1)
    f = {"runs": RUNS, "precip": rng.random((12, 1, 21, len(gefs.LATS), len(gefs.LONS))), "temp": 268 + 8 * rng.random((12, 1, 21, len(gefs.LATS), len(gefs.LONS)))}
    ground = np.full((len(gefs.LATS), len(gefs.LONS)), 2200.0)
    d = {n: ecmwf_rival.features(f, ground, sites, n).set_index(["site_id", "date"]) for n in (1, 2, 3)}
    day = RUNS[6] + pd.Timedelta(days=lead)
    for back in (1, 2, 3):
        said = d[max(lead - back, 1)].snow_log[("a", day - pd.Timedelta(days=back))]
        assert d[lead][f"past{back}_snow_log"][("a", day)] == pytest.approx(said)


def test_the_rule_stops_at_the_first_lead_that_fails():
    yes, no = {"clearly_better": True, "calls_hold": True}, {"clearly_better": True, "calls_hold": False}
    assert leads.horizon({1: yes, 2: yes, 3: no, 4: yes, 5: yes}) == 2
    assert leads.horizon(dict.fromkeys(leads.LEADS, yes)) == 5


def test_the_website_shows_the_committed_scores():
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("leads_summary", root / "scripts" / "site" / "leads_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.build() == json.loads((root / "web" / "data" / "leads.json").read_text(encoding="utf-8"))  # rerun the script if this fails
