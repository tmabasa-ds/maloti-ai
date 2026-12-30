import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import blind
from maloti.protocol import load_protocol
from maloti.schemas import ContractError

PROTO = load_protocol("protocol/protocol.json")
ROOT = Path(__file__).resolve().parents[1]
U = {"bootstrap_draws": 400, "seed": 1}


def scored(ours, noaa=0.3, satellite=0.3, seed=0):
    rng = np.random.default_rng(seed)
    f = pd.concat([pd.DataFrame({"winter": w, "date": np.repeat(pd.date_range(f"{w}-05-01", periods=150), 10)}) for w in (2025, 2026)], ignore_index=True)
    f["y"] = np.repeat(rng.random(300) < 0.2, 10).astype(int)
    off = lambda e: np.where(f.y == 1, 1 - e, e)  # noqa: E731
    return f.assign(**{blind.MODEL: off(ours), blind.NOAA: off(noaa), blind.SATELLITE: off(satellite)})


def test_test_winters_stay_shut_without_the_planned_run(monkeypatch, tmp_path):
    monkeypatch.delenv("MALOTI_BLIND_TEST", raising=False)
    assert blind.may_read(2024) and not blind.may_read(2025) and not blind.may_read(2026)
    monkeypatch.setenv("MALOTI_BLIND_TEST", "open")
    monkeypatch.setattr(blind, "FROZEN", tmp_path)
    assert not blind.may_read(2025)  # nothing frozen yet
    (tmp_path / "model.pkl.xz").write_bytes(b"models")
    (tmp_path / "model.json").write_text(json.dumps({"sha256": blind.sha256(tmp_path / "model.pkl.xz")}))
    assert blind.may_read(2025) and not blind.may_read(2027)
    (tmp_path / "model.pkl.xz").write_bytes(b"other models")
    assert not blind.may_read(2025)
    with pytest.raises(ContractError):
        blind.load(tmp_path)


def test_opening_the_seal_changes_nothing_else():
    a, b = PROTO.raw, blind.opened(PROTO).raw
    assert [s["test_year"] for s in b["splits"]["stages"]] == [3025, 3026] and [s["test_year"] for s in a["splits"]["stages"]] == [2025, 2026]
    assert {k: v for k, v in a.items() if k != "splits"} == {k: v for k, v in b.items() if k != "splits"}


def test_verdict_needs_all_four_ranges():
    rivals = list(blind.PASS_RIVALS)
    good, tie, bad = (blind.judge(scored(e), rivals, U) for e in (0.1, 0.3, 0.5))
    mixed = blind.judge(scored(0.1, satellite=0.1), rivals, U)
    assert blind.verdict(good, good) == "passed"
    assert blind.verdict(good, tie) == blind.verdict(mixed, good) == "not shown"
    assert blind.verdict(good, bad) == "failed"
    assert blind.verdict(good, {**good, "snowy_days": 9}) == "cannot decide"
    assert good["over"][blind.NOAA]["removed"] == pytest.approx(1 - 0.01 / 0.09) and good["over"][blind.NOAA]["weeks"] == 44


def test_rivals_see_what_they_should():
    ours, satellite, noaa = (blind.COLUMNS[n] for n in (blind.MODEL, blind.SATELLITE, blind.NOAA))
    assert {c for c in satellite if c not in ours} == set()
    assert not [c for c in satellite if c.startswith(("site_", "grid_", "gefs"))]
    assert not [c for c in noaa if c.startswith(("look", "persist", "read_", "amount", "near", "alike", "aqua", "wide", "region", "day"))]


def test_the_website_shows_the_committed_blind_test():
    spec = importlib.util.spec_from_file_location("blind_summary", ROOT / "scripts" / "site" / "blind_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rec = mod.build()
    assert rec == json.loads((ROOT / "web" / "data" / "blind.json").read_text(encoding="utf-8"))  # rerun the script if this fails
    result = json.loads((ROOT / "data" / "practice" / "blind_test.json").read_text(encoding="utf-8"))
    assert rec["verdict"] == blind.verdict(result["judges"]["own_record"], result["judges"]["sentinel2"])
    assert rec["model_sha256"] == blind.sha256(blind.FROZEN / "model.pkl.xz")


def test_the_website_charts_match_the_blind_test():
    c = json.loads((ROOT / "web" / "data" / "blind_charts.json").read_text(encoding="utf-8"))
    r = json.loads((ROOT / "data" / "practice" / "blind_test.json").read_text(encoding="utf-8"))["judges"]["sentinel2"]
    assert sum(b["n"] for b in c["reliability"]) == sum(m["n"] for m in c["months"]) == r["mornings"]
    assert sum(m["snowy"] for m in c["months"]) == r["snowy"]
    found = sum(m["maloti"] * m["snowy"] for m in c["months"])
    assert found / r["snowy"] == pytest.approx(r["calls"][blind.MODEL]["caught"], abs=1e-3)


def test_the_matched_false_alarms_are_no_more_than_noaa_raised():
    c = json.loads((ROOT / "web" / "data" / "blind_charts.json").read_text(encoding="utf-8"))["matched"]
    r = json.loads((ROOT / "data" / "practice" / "blind_test.json").read_text(encoding="utf-8"))["judges"]["sentinel2"]
    noaa = r["calls"][blind.NOAA]
    assert c["false"] <= noaa["called"] - round(noaa["caught"] * r["snowy"])
    assert noaa["caught"] * r["snowy"] < c["found"] <= r["calls"][blind.MODEL]["caught"] * r["snowy"]
