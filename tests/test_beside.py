"""The version scored beside the map in winter 2027 (docs/SNOW_MAP_BESIDE_2027_DESIGN.md)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / n) for n in ("map", "live", "data")]
from maloti.providers import gefs  # noqa: E402

_far = gefs.FAR_STEPS, gefs.FAR_SWE_STEPS
import beside  # noqa: E402

gefs.FAR_STEPS, gefs.FAR_SWE_STEPS = _far  # the map's scripts stop at hour 78; other tests read up to hour 126

U = {"bootstrap_draws": 200, "seed": 1}


def mornings(year: int, new: float, weeks: int = 8, each: int = 400) -> pd.DataFrame:
    """Fresh mornings, half of them snowy, where the map says 0.4 or 0.3 and the new version `new` or 0.3."""
    days = pd.date_range(f"{year}-06-01", periods=weeks, freq="7D").repeat(each)
    y = np.tile([0, 1], len(days) // 2)
    return pd.DataFrame({"site_id": np.tile(np.arange(each), weeks), "date": days, "winter": year, "y": y, "now": np.where(y, 0.4, 0.3), "noaa": 0.5,
                         "satellite": 0.1, beside.blind.MODEL: np.where(y, new, 0.3)})


def test_the_map_changes_only_when_every_rule_holds():
    good = beside.decide(mornings(2027, 0.7), mornings(2026, 0.7), U)
    assert good["enough_snow"] and good["claim"] and good["change_the_map"] and all(good["rules"].values())
    worse = beside.decide(mornings(2027, 0.35), mornings(2026, 0.7), U)
    assert not worse["rules"]["fresh_less_error"] and not worse["claim"] and not worse["change_the_map"]
    few = beside.decide(mornings(2027, 0.7, weeks=4), mornings(2026, 0.7), U)
    assert all(few["rules"].values()) and not few["claim"] and not few["change_the_map"]


def test_late_files_do_not_count(tmp_path):
    (tmp_path / "chances").mkdir()
    for day in ("2027-06-01", "2027-06-02"):
        np.savez(tmp_path / "chances" / f"{day}-2.npz", meta=json.dumps({"ecmwf": day.endswith("1"), "models": {}}), site_id=np.array(["a"]), **{n: [0.5] for n in beside.VERSIONS})
    q, about = beside.kept(tmp_path, 2, lambda f: pd.Timestamp("2027-05-30 21:00"))
    assert len(q) == 2 and about["late"] == 0 and about["without_ecmwf"] == 1 and about["missing"] == 151
    q, about = beside.kept(tmp_path, 2, lambda f: pd.Timestamp("2027-05-31 00:00"))
    assert list(q.date) == [pd.Timestamp("2027-06-02")] and about["late"] == 1


def test_the_score_is_not_read_early_or_twice(tmp_path, monkeypatch):
    args = ["score", "--store", str(tmp_path), "--out", str(tmp_path / "out.json")]
    monkeypatch.setattr(beside, "READ_FROM", pd.Timestamp("2100-01-01"))
    with pytest.raises(SystemExit, match="read once"):
        beside.main(args)
    monkeypatch.setattr(beside, "READ_FROM", pd.Timestamp("2000-01-01"))
    (tmp_path / "out.json").write_text("{}")
    with pytest.raises(SystemExit, match="already"):
        beside.main(args)


def test_it_writes_to_its_own_branch_only():
    flow = (ROOT / ".github" / "workflows" / "beside.yml").read_text(encoding="utf-8")
    assert [line.split("HEAD:")[1].split()[0] for line in flow.splitlines() if "git push" in line] == ["beside"]
    assert not any("beside/" in f.read_text(encoding="utf-8") for f in (ROOT / "web" / "components").glob("*.tsx"))
