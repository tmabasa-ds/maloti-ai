"""The Next.js site in web/ reads record.json. If the engine changes its shape, this test fails first, so the site is updated on purpose."""
import json
from pathlib import Path

from maloti.cli import main

WEB_RECORD = Path(__file__).resolve().parents[1] / "web" / "data" / "record.json"
TOP = {"schema", "maloti_version", "generated_utc", "synthetic", "protocol", "lock", "attestations", "required_attestations", "development", "stages", "audit", "sites", "ledger"}
STAGE_RESULT = {"synthetic", "stage", "role", "train_years", "test_year", "events_test", "reference", "candidate", "secondary", "controls", "holdout_status", "metrics",
                "unseen_site", "ifs_cycle_split", "reliability", "verdict"}


def check_shape(rec):
    assert rec["schema"] == "maloti.record/1" and TOP <= set(rec)
    assert {"version", "sha256", "question", "decision_rule"} <= set(rec["protocol"])
    assert {"power", "blocked_cv"} <= set(rec["development"])
    for st in rec["stages"]:
        assert {"name", "role", "train_years", "test_year", "state", "result"} <= set(st)
        if st["result"]:
            assert STAGE_RESULT <= set(st["result"])
            assert {"status", "plain", "checks", "context"} <= set(st["result"]["verdict"])
    assert {"site_id", "latitude", "longitude", "elevation_m", "development_events", "rows"} <= set(rec["sites"][0])
    assert {"forecast_snowfall_bin", "rows", "eligible_share"} <= set(rec["audit"]["forecast_snowfall"][0])


def test_engine_record_has_the_shape_the_website_reads(tmp_path):
    main(["--root", str(tmp_path), "demo", "--out", str(tmp_path / "d")])
    check_shape(json.loads((tmp_path / "d" / "runs" / "record" / "record.json").read_text(encoding="utf-8")))


def test_the_record_committed_in_web_matches_the_contract():
    rec = json.loads(WEB_RECORD.read_text(encoding="utf-8"))
    check_shape(rec)
