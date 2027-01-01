"""The snow map: a place gets what a site gets, hears only the sites, and never itself."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import everywhere, fine, live, looks, round3
from maloti.schemas import ContractError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "data"))
SITES = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
PLACES = pd.read_csv(ROOT / "data" / "map" / "places.csv.gz")


def test_a_place_is_measured_exactly_as_a_site_is():
    import viirs_raw

    rng, s = np.random.default_rng(0), SITES.iloc[5]
    lat, lon = s.latitude + rng.uniform(-0.04, 0.04, 900), s.longitude + rng.uniform(-0.04, 0.04, 900)
    v = {b: np.where(rng.random(900) < 0.05, np.nan, rng.uniform(0.01, 1, 900) if b[0] == "r" else rng.uniform(250, 300, 900)) for b in everywhere.BANDS}
    sat = np.array([5.0e6, 3.0e6, -4.0e6])
    got = everywhere.describe(lat, lon, sat, v, SITES.iloc[[5, 60]])
    near = np.hypot((lat - s.latitude) * 111_200, (lon - s.longitude) * 111_320 * np.cos(np.radians(s.latitude))) <= 3000
    want = viirs_raw.describe({b: x[near] for b, x in v.items()}, got.angle[0])
    assert list(got.site_id) == [s.site_id]
    assert all(np.isclose(got[c][0], x, rtol=1e-9) for c, x in want.items())


def test_a_place_hears_the_sites_only_and_never_a_site_that_is_itself():
    here = SITES.iloc[[0]].assign(site_id="P1")
    both = pd.concat([SITES, here, here.assign(site_id="P2", latitude=here.latitude + 0.1)], ignore_index=True)
    before = round3.distances
    with everywhere.heard_from(SITES):
        d = round3.distances(both)
    assert round3.distances is before
    n = len(SITES)
    assert np.isinf(d[n:]).all()  # places say nothing
    assert np.isinf(d[0, n]) and np.isfinite(d[1:n, n]).all()
    assert np.allclose(np.where(np.eye(n, dtype=bool), 0, d[:n, :n]), np.where(np.eye(n, dtype=bool), 0, before(SITES)))  # sites hear what they always heard


def test_places_and_cells_line_up():
    assert everywhere.lattice().site_id.equals(PLACES.site_id)
    p, i = everywhere.cells_near(PLACES[PLACES.elevation_m > 2800])
    assert 100 < np.bincount(p).mean() < 120
    g = fine.Ground.load()
    height = g.cell["height"]
    k = PLACES.elevation_m > 2800
    assert np.abs(np.bincount(p, height[i]) / np.bincount(p) - PLACES.elevation_m[k]).mean() < 15
    assert np.allclose(g.spread(PLACES.latitude.to_numpy())[g.inside].min(), everywhere.BOX["south"], atol=0.02)


def test_the_circle_around_a_cell():
    cells = np.ones((everywhere.NY, everywhere.NX), "uint8")
    cells[100, 100] = 2
    seen, snow = fine.around(cells)
    assert np.isclose(seen[200, 200], 1) and np.isclose(snow[100, 106], 1 / 113) and snow[100, 107] == 0


def test_the_website_shows_the_recorded_scores():
    site, full, second = (json.loads((ROOT / p).read_text()) for p in ("web/data/map.json", "data/map/between_sites.json", "data/map/second.json"))
    new = full["new_ground"]
    assert site["places"] == full["places"] and site["mornings"] == new["mornings"] and all(full["holds"].values()) and second["used"]
    assert site["squares"] == {k: second["maps"]["two"][k] for k in ("right", "found")}
    assert site["calls"]["maloti"]["right"] == new["calls"]["alike"]["right"] and site["calls"]["noaa"]["caught"] == new["calls"]["noaa"]["caught"]
    assert all(site["removed"][r] == new["over"][r]["removed"] for r in ("noaa", "ecmwf", "satellite"))
    assert all((ROOT / "web" / "public" / "map" / f"{d['date']}.png").exists() for d in site["days"])


def test_a_pass_laid_on_the_squares_finds_its_own_pixels(tmp_path):
    cells = np.array([100 * everywhere.NX + 100, 100 * everywhere.NX + 300])
    lats, lons = np.meshgrid(np.arange(-28.9, -28.84, 0.003), np.arange(27.9, 28.1, 0.003))
    lat, lon = lats.ravel(), lons.ravel()
    x, y = everywhere.to_cells(lat, lon)
    raw = np.where(x < 101, 6000, 2000).astype("uint16")
    names = np.array(["20240601_t1130000", "20240601_t1131000"])
    f = {"lat": lat, "lon": lon, "r1": raw, "r3": np.full(len(lat), 2000, "uint16"), "r1_f": np.array([1e-4, 0]), "r3_f": np.array([1e-4, 0])}
    half = np.arange(len(lat)) % 2 == 0
    file = tmp_path / "n20_2024-06-01.npz"
    np.savez(file, names=names, **{f"{j}_{k}": v if k.endswith("_f") else v[half if j == 0 else ~half] for j in (0, 1) for k, v in f.items()})
    got = looks.passes(file, cells)
    assert len(got) == 1 and len(got[0][0]) == 2  # two files a minute apart are one pass
    nd = got[0][1]["nd"]
    col, row = cells % everywhere.NX + 0.5, cells // everywhere.NX + 0.5
    far = np.array([np.hypot(x - c, y - r).min() for c, r in zip(col, row, strict=True)])
    assert np.isclose(nd[0], 0.5)
    assert np.array_equal(np.isfinite(nd), far <= looks.REACH_M / everywhere.CELL_M)


def test_memory_keeps_the_last_clear_look_and_counts_its_days():
    m, one = looks.Memory(2), np.ones(2, "float32")
    m.add({"nd": one * 0.7, "r1": one * 0.5, "cloud": np.array([0.1, 0.9])}, one * 0.3, one)
    m.add({"nd": one * -0.2, "r1": one * 0.9, "cloud": one * 0.9}, one * 0, one * 0)
    nd, _, age, amount, eve = m.inputs()[:, :5].T
    assert np.isclose(nd[0], 0.7) and age[0] == 2 and np.isclose(amount[0], 0.3) and np.isnan([nd[1], age[1]]).all() and np.allclose(eve, -0.2)


def test_longer_leads_are_asked_only_with_models_taught_for_them_and_shown_only_if_they_passed():
    record = json.loads((ROOT / "data" / "map" / "days.json").read_text())
    site = json.loads((ROOT / "web" / "data" / "map.json").read_text())
    passed = [n for n in (2, 3) if all(all(record["leads"][str(k)]["rules"].values()) for k in range(2, n + 1))]
    assert record["shown"] == passed == [int(k) for k in sorted(site["ahead"])]
    for n, a in site["ahead"].items():
        assert a["removed"]["noaa"] == record["leads"][n]["places"]["over"]["noaa"]["removed"] and a["squares"]["found"] == record["leads"][n]["squares"]["maps"]["two"]["found"]
        assert all((ROOT / "web" / "public" / "map" / f"{d['date']}-{n}.png").exists() for d in site["days"])
    t, _ = live.load(ROOT / "models" / "live")
    with pytest.raises(ContractError):
        everywhere.chances(t, None, None, None, None, {}, lead=2)


def test_the_daily_job_keeps_the_mornings_past_the_last_run(tmp_path):
    from maloti import mountain
    from maloti.providers import gefs
    runs, n = pd.date_range("2026-05-01", periods=3), {"wind": 1}
    for name, far, steps in (("near", False, gefs.STEPS), ("far", True, gefs.FAR_STEPS)):
        np.savez(tmp_path / f"{name}.npz", meta=json.dumps({"source": "operational", "hum_kind": "dewpoint", "runs": [f"{r:%Y-%m-%d}" for r in runs], "steps": steps}),
                 **{k: np.full((3, n.get(k, len(gefs.MEMBERS)), v, len(gefs.LATS), len(gefs.LONS)), 20000, np.uint16) for k, v in gefs.sizes(far).items()})
    ground = pd.read_csv(ROOT / "data" / "practice" / "gefs_orography.csv", index_col=0).to_numpy()
    days = lambda **k: mountain.season_features(tmp_path / "near.npz", SITES[:2], ground, 2, tmp_path / "far.npz", **k).date.max()  # noqa: E731
    assert days() == runs[-1] + pd.Timedelta(days=1) and days(beyond=True) == runs[-1] + pd.Timedelta(days=2)
