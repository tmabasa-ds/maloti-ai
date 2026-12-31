"""The snow map: a place gets what a site gets, hears only the sites, and never itself."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from maloti import everywhere, fine, round3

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
    site, full, second = (json.loads((ROOT / p).read_text()) for p in ("web/data/map.json", "data/map/between_sites.json", "data/map/fine.json"))
    new = full["new_ground"]
    assert site["places"] == full["places"] and site["mornings"] == new["mornings"] and all(full["holds"].values()) and second["used"]
    assert site["squares"] == {k: second[k] for k in ("right", "caught")}
    assert site["calls"]["maloti"]["right"] == new["calls"]["alike"]["right"] and site["calls"]["noaa"]["caught"] == new["calls"]["noaa"]["caught"]
    assert all(site["removed"][r] == new["over"][r]["removed"] for r in ("noaa", "ecmwf", "satellite"))
    assert all((ROOT / "web" / "public" / "map" / f"{d['date']}.png").exists() for d in site["days"])
