"""WeatherNext 2 inside our models: what is swapped, and the verdict as written."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts" / "data"))
import weathernext_input_run as run  # noqa: E402


def test_swap_drops_the_forecast_and_keeps_the_satellites():
    assert not [c for c in run.KEPT if c.startswith("site_")] and "alike_snow" in run.KEPT
    assert len(set(run.OURS) - set(run.KEPT)) > 10 and set(run.NEW) <= set(run.INPUTS["swap"])


def judged(low, better, level):
    return {"level": {"google": level, "ours": 0.9}, "pairs": [{"model": "google", "against": "ours", "skill_95pct": [low, 0.3], "winters_better": better}]}


def test_verdict_needs_all_three_on_both_judges():
    good = judged(0.01, 2, 0.95)
    assert run.verdict({"sentinel2": good, "own_record": good})["helps"]
    for bad in (judged(-0.01, 3, 0.95), judged(0.01, 1, 0.95), judged(0.01, 3, 1.4)):
        assert not run.verdict({"sentinel2": good, "own_record": bad})["helps"]
