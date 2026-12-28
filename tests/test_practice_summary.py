import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_website_shows_the_committed_practice_scores():
    spec = importlib.util.spec_from_file_location("practice_summary", ROOT / "scripts" / "site" / "practice_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rec = mod.build()
    assert rec == json.loads((ROOT / "web" / "data" / "practice.json").read_text(encoding="utf-8"))  # rerun the script if this fails
    years = [w["year"] for w in rec["winters"]]
    assert len(years) == 24 and max(years) == 2024  # the held-back winters are never read
    no_forecast = sum(b["clear"] for b in rec["bands"]) - sum(w["clear"] for w in rec["winters"])
    assert 0 <= no_forecast <= 2 * len(rec["sites"])  # NOAA lacks the files for two mornings
    for key in ("months", "bands", "sites"):  # labels and scores describe the same mornings, bar those with no forecast
        total = sum(v if key == "months" else v["snowy"] for v in rec[key])
        assert 0 <= total - sum(w["snowy"] for w in rec["winters"]) <= no_forecast
