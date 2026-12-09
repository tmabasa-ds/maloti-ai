import pytest

from maloti.verdict import decide, interval_state


def stage(skill=(.01, .09), vs_w=(.001, .02), unseen=(.001, .02), events=100, site_fx=(-.01, .01)):
    return {"events_train": events, "events_test": events, "candidate": "terrain_logistic",
            "metrics": {"terrain_logistic": {"skill_95pct": list(skill)}},
            "contrasts": {"terrain_vs_weather_only": {"delta_brier_95pct": list(vs_w)}, "terrain_vs_site_effects": {"delta_brier_95pct": list(site_fx)}},
            "unseen_site": {"status": "ok", "pairs": {"terrain_vs_weather_only": {"delta_brier_95pct": list(unseen)}}} if unseen else {"status": "skipped"}}


@pytest.mark.parametrize("lo,hi,exp", [(.1, .2, "pass"), (-.2, -.1, "worse"), (-.1, .1, "inconclusive"), (0.0, .1, "inconclusive")])
def test_interval_state(lo, hi, exp):
    assert interval_state(lo, hi) == exp


def test_supported_needs_all_three():
    assert decide(stage(), 30)["status"] == "supported"


def test_one_worse_check_is_not_supported():
    assert decide(stage(unseen=(-.03, -.001)), 30)["status"] == "not_supported"
    assert decide(stage(vs_w=(-.03, -.001)), 30)["status"] == "not_supported"
    assert decide(stage(skill=(-.1, -.01)), 30)["status"] == "not_supported"


def test_overlap_is_inconclusive():
    assert decide(stage(skill=(-.02, .08)), 30)["status"] == "inconclusive"


def test_missing_unseen_site_check_cannot_support():
    v = decide(stage(unseen=None), 30)
    assert v["status"] == "inconclusive" and v["checks"][2]["state"] == "unavailable"


def test_underpowered_beats_everything():
    assert decide(stage(events=10), 30)["status"] == "underpowered"


def test_site_effects_are_context_only():
    assert decide(stage(site_fx=(-.05, -.02)), 30)["status"] == "supported"
