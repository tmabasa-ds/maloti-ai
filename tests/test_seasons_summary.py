import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_site_summary_matches_the_committed_event_counts(tmp_path):
    spec = importlib.util.spec_from_file_location("seasons_summary", ROOT / "scripts" / "site" / "seasons_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path / "seasons.json"
    assert mod.main(["--out", str(out)]) == 0
    d = json.loads(out.read_text())
    counts = {s["year"]: s["events"] for s in d["seasons"]}
    assert counts == {2016: 32, 2017: 11, 2018: 4, 2019: 1, 2020: 0, 2021: 5, 2022: 28, 2023: 7, 2024: 5}
    assert all(2025 > s["year"] for s in d["seasons"])  # sealed test seasons are never read
