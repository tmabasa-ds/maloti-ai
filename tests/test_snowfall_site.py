import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_website_shows_the_committed_snowfall_check():
    spec = importlib.util.spec_from_file_location("snowfall_summary", ROOT / "scripts" / "site" / "snowfall_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.build() == json.loads((ROOT / "web" / "data" / "snowfall.json").read_text(encoding="utf-8"))  # rerun the script if this fails


def test_the_grouped_sites_match_the_records():
    spec = importlib.util.spec_from_file_location("ranking_summary", ROOT / "scripts" / "site" / "ranking_summary.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.build() == json.loads((ROOT / "web" / "data" / "ranking.json").read_text(encoding="utf-8"))  # rerun the script if this fails
