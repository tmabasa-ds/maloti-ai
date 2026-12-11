"""Protocol 1.1.0: lead times, the persistence rival, the stricter snow label, storm visibility and the VIIRS handover."""
import copy
import json

import numpy as np
import pandas as pd
import pytest

from maloti.audit import storm_visibility
from maloti.dataset import persistence_features, prepare
from maloti.experiment import prepare_all, prepare_leads, run_stage
from maloti.protocol import ProtocolError, validate
from maloti.providers import openmeteo
from maloti.schemas import ContractError, validate_observations, validate_weather
from maloti.synthetic import synthetic_data, with_leads
from maloti.viirs import aggregate, buffer_points, crosswalk, visible_years


def raw(proto):
    return copy.deepcopy(proto.raw)


@pytest.mark.parametrize("edit,match", [
    (lambda r: r["forecast"].update(lead_days_secondary=[1, 2]), "Lead days"),
    (lambda r: r["forecast"].update(lead_days_secondary=[2, 2]), "Lead days"),
    (lambda r: r["forecast"].update(lead_days_primary=0), "Lead days"),
    (lambda r: r["endpoint"].update(ndsi_sensitivity=[0.4]), "Snow label"),
    (lambda r: r["persistence"].update(image_lag_after_run_day=0), "Persistence"),
    (lambda r: r["comparison"].update(rival="crystal_ball"), "Unknown model"),
    (lambda r: r.pop("satellite"), "missing sections"),
])
def test_new_protocol_fields_are_validated(proto, edit, match):
    r = raw(proto)
    edit(r)
    with pytest.raises(ProtocolError, match=match):
        validate(r)


def test_protocol_pre_registers_the_additions(proto):
    assert proto.version == "1.2.1"
    assert proto.lead_days_primary == 1 and proto.lead_days_secondary == (2, 3, 4, 5)
    assert proto["endpoint"]["ndsi_snow_min"] == 0.4 and proto["comparison"]["rival"] == "persistence"
    assert "persistence_image_available_before_issue" in proto["gates"]["required_attestations"]
    assert proto.image_lag_days(1) == 2 and proto.image_lag_days(5) == 6


def test_persistence_uses_only_images_before_the_run_day():
    days = pd.date_range("2025-06-01", periods=10)
    obs = pd.DataFrame({"site_id": "A", "date": days, "y": [1, np.nan, 0, np.nan, np.nan, np.nan, np.nan, np.nan, np.nan, 1]})
    p = persistence_features(obs, lag_days=2, max_age_days=3).set_index("date")
    # Target 06-05: newest usable image is 06-03 (label 0), two days old.
    assert p.loc["2025-06-05", "persist_snow"] == 0 and p.loc["2025-06-05", "persist_age_days"] == 2
    # Target 06-04: 06-02 is cloudy, so 06-01 (label 1), three days old.
    assert p.loc["2025-06-04", "persist_snow"] == 1 and p.loc["2025-06-04", "persist_age_days"] == 3
    # Target 06-08: 06-03 is now more than three looks back: nothing in range.
    assert p.loc["2025-06-08", "persist_snow"] == 0 and p.loc["2025-06-08", "persist_age_days"] == 5
    # The label on 06-10 can never reach 06-10 or 06-11.
    assert p.loc["2025-06-10", "persist_snow"] == 0 and p.loc["2025-06-11", "persist_snow"] == 0


def test_persistence_never_sees_the_target_day_or_the_day_before(data, proto):
    s, o, w = data
    a = prepare(s, o, w, proto)
    o2 = o.copy()
    hit = (o2.date.astype(str) >= "2025-07-09") & (o2.date.astype(str) <= "2025-07-10")
    o2.loc[hit, "snow_pixel_share"] = o2.loc[hit, "valid_fraction"]
    b = prepare(s, o2, w, proto)
    cols = ["persist_snow", "persist_age_days"]
    day = a.date == pd.Timestamp("2025-07-10")
    pd.testing.assert_frame_equal(a.loc[day, cols].reset_index(drop=True), b.loc[day, cols].reset_index(drop=True))


def test_observations_must_carry_the_protocol_threshold(data, proto):
    _, o, _ = data
    with pytest.raises(ContractError, match="no ndsi_threshold"):
        validate_observations(o.drop(columns="ndsi_threshold"), 0.4)
    with pytest.raises(ContractError, match="NDSI threshold"):
        validate_observations(o.assign(ndsi_threshold=0.0), 0.4)
    bad = o.copy()
    bad.loc[0, "snow_pixel_share_ndsi10"] = bad.loc[0, "valid_fraction"] + 0.1
    with pytest.raises(ContractError, match="ndsi10"):
        validate_observations(bad, 0.4)


def test_lead_days_must_match_the_run(data):
    _, _, w = data
    lw = with_leads(w, (3,))
    validate_weather(lw, "ecmwf_ifs")
    lw.loc[lw.lead_days == 3, "lead_days"] = 2
    with pytest.raises(ContractError, match="issue time"):
        validate_weather(lw, "ecmwf_ifs")


def test_old_weather_files_count_as_next_day(data, proto):
    s, o, w = data
    a = prepare(s, o, w, proto)
    b = prepare(s, o, with_leads(w, (2,)), proto)
    pd.testing.assert_frame_equal(a, b)


def test_fetch_uses_an_earlier_run_for_longer_leads(tmp_path, monkeypatch, proto):
    from tests.test_provider import FakeResponse, record
    pd.DataFrame({"site_id": ["A"], "latitude": [-29.0], "longitude": [28.5], "elevation_m": [2500], "slope_deg": [5], "aspect_sin": [.1],
                  "aspect_cos": [.9]}).to_csv(tmp_path / "sites.csv", index=False)
    seen = []

    def get(url, params=None, timeout=None, headers=None):
        seen.append(params)
        r = record(0, params["run"])
        n = 24 * params["forecast_days"]
        r["hourly"] = {k: (pd.date_range(params["run"], periods=n, freq="h").strftime("%Y-%m-%dT%H:%M").tolist() if k == "time" else [0.1] * n) for k in r["hourly"]}
        return FakeResponse([r])

    monkeypatch.setattr(openmeteo.requests, "get", get)
    openmeteo.fetch(proto, tmp_path / "sites.csv", "2024-06-05", "2024-06-05", tmp_path / "w3.csv", tmp_path / "cache", 0.0, lead_days=3)
    assert seen[0]["run"] == "2024-06-02T00:00" and seen[0]["forecast_days"] == 4
    out = pd.read_csv(tmp_path / "w3.csv")
    assert out.lead_days.eq(3).all()
    validate_weather(out, "ecmwf_ifs")
    with pytest.raises(ValueError, match="not in the protocol"):
        openmeteo.fetch(proto, tmp_path / "sites.csv", "2024-06-05", "2024-06-05", tmp_path / "w9.csv", tmp_path / "cache", 0.0, lead_days=9)


def test_storm_visibility_never_reads_labels(data, proto):
    s, o, w = data
    d = prepare(s, o, w, proto)
    flipped = d.assign(y=1 - d.y)
    pd.testing.assert_frame_equal(storm_visibility(d, proto), storm_visibility(flipped, proto))
    assert {"clear_share_storm", "clear_share_calm", "storm_seen_share"} <= set(storm_visibility(d, proto).columns)


@pytest.fixture(scope="module")
def stage_rec(tmp_path_factory, proto):
    s, o, w = synthetic_data()
    w = with_leads(w, (2, 4))
    d = prepare_all(s, o, w, proto)
    return run_stage(d, s, proto, proto.primary_stage, tmp_path_factory.mktemp("v11"), synthetic=True, by_lead=prepare_leads(s, o, w, proto))


def test_stage_reports_secondary_leads_separately(stage_rec):
    leads = stage_rec["secondary_leads"]
    assert set(leads) == {"2", "3", "4", "5"}
    assert leads["3"]["status"] == "no_forecasts" and leads["5"]["status"] == "no_forecasts"
    for k in ("2", "4"):
        assert leads[k]["status"] == "ok" and leads[k]["role"] == "secondary" and leads[k]["lead_days"] == int(k)
        assert leads[k]["verdict"]["status"] in {"supported", "not_supported", "inconclusive", "underpowered"}
    assert stage_rec["lead_days"] == 1


def test_stage_reports_rival_label_sensitivity_and_cloud(stage_rec):
    r = stage_rec["rival"]
    assert r["model"] == "persistence" and r["image_lag_days"] == 2
    assert r["terrain_logistic_vs_persistence"]["state"] in {"pass", "worse", "inconclusive"}
    assert "persistence" in stage_rec["metrics"] and "terrain_persistence" in stage_rec["metrics"]
    assert stage_rec["label_sensitivity"][0]["ndsi_threshold"] == 0.1 and stage_rec["label_sensitivity"][0]["status"] == "ok"
    assert stage_rec["storm_visibility"][0]["year"] == stage_rec["test_year"]


def test_viirs_points_cover_the_buffer(proto):
    s, _, _ = synthetic_data()
    pts = buffer_points(s.head(2), proto["satellite"]["buffer_m"])
    per = pts.groupby("Category").size()
    assert per.nunique() == 1 and 150 < per.iloc[0] < 220  # about pi * 3000^2 / 375^2
    site = s.iloc[0]
    assert abs(pts[pts.Category == site.site_id].Latitude.mean() - site.latitude) < 1e-6


def appeears(site, date, ndsi, qa):
    return pd.DataFrame({"ID": [f"{site}_{i}" for i in range(len(ndsi))], "Category": site, "Date": date,
                         "VJ110A1_002_NDSI_Snow_Cover": ndsi, "VJ110A1_002_Basic_QA": qa})


def test_viirs_aggregate_matches_the_modis_label_rules(proto):
    pts = appeears("A", "2025-07-01", [0, 20, 50, 80, 250], [0, 0, 1, 2, 0])
    out = aggregate(pts, proto, "VJ110A1.002")
    r = out.iloc[0]
    assert r.valid_fraction == pytest.approx(3 / 5)  # cloud code 250 and QA 2 are not valid
    assert r.snow_pixel_share == pytest.approx(1 / 5)  # only NDSI 50 with good QA
    assert r.snow_pixel_share_ndsi10 == pytest.approx(2 / 5)
    validate_observations(out, proto["endpoint"]["ndsi_snow_min"])
    with pytest.raises(ContractError, match="NDSI_Snow_Cover"):
        aggregate(pts.rename(columns={"VJ110A1_002_NDSI_Snow_Cover": "x"}), proto, "VJ110A1.002")


def test_crosswalk_keeps_sealed_seasons_sealed(proto):
    s, o, _ = synthetic_data()
    states = {"primary": "sealed", "model_upgrade": "sealed"}
    assert visible_years(proto, states) == set(range(2016, 2025))
    rec = crosswalk(o, o.copy(), proto, states)
    by = {y["year"]: y for y in rec["years"]}
    assert by[2024]["status"] == "pass" and by[2024]["agreement"] == 1.0
    assert by[2025]["status"] == "sealed" and "agreement" not in by[2025] and rec["handover"] == "not_yet"
    rec = crosswalk(o, o.copy(), proto, {"primary": "opened", "model_upgrade": "opened"})
    assert rec["handover"] == "allowed"
    v = o.copy()
    v["snow_pixel_share"] = v.valid_fraction  # VIIRS says snow everywhere
    assert crosswalk(o, v, proto, {"primary": "opened", "model_upgrade": "opened"})["handover"] == "not_yet"
    json.dumps(rec)
