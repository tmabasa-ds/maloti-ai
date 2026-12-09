"""The decision rule from the protocol, applied mechanically. It never says "proved", only supported, not supported, inconclusive or underpowered.

What separates real terrain skill from site identity is performance at sites the model never saw, measured against weather alone.
The site-intercept model is shown as context, not as a pass mark: a free intercept per site is more flexible than four terrain columns,
so beating it is not a fair bar for terrain physics.
"""
from __future__ import annotations


def interval_state(lo: float, hi: float) -> str:
    return "pass" if lo > 0 else "worse" if hi < 0 else "inconclusive"


def decide(stage: dict, min_events: int) -> dict:
    """`stage` is a stage record. Returns the checks, context and an overall status."""
    if stage["events_test"] < min_events or stage["events_train"] < min_events:
        return {"status": "underpowered", "checks": [], "context": None, "min_events": min_events,
                "plain": f"Too few snow events to judge: {stage['events_train']} in training and {stage['events_test']} in the test season, against a minimum of {min_events}."}
    cand, c, u = stage["candidate"], stage["contrasts"], stage["unseen_site"]
    skill = stage["metrics"][cand]["skill_95pct"]
    w = c["terrain_vs_weather_only"]["delta_brier_95pct"]
    checks = [
        {"id": "vs_reference", "label": "Terrain model against the raw forecast", "state": interval_state(*skill), "interval": skill, "unit": "Brier skill"},
        {"id": "vs_weather_only", "label": "Terrain model against weather only", "state": interval_state(*w), "interval": w, "unit": "Brier difference"},
    ]
    pair = (u.get("pairs") or {}).get("terrain_vs_weather_only") if u.get("status") == "ok" else None
    if pair:
        iv = pair["delta_brier_95pct"]
        checks.append({"id": "unseen_vs_weather_only", "label": "Terrain model against weather only, at sites it never saw", "state": interval_state(*iv), "interval": iv, "unit": "Brier difference"})
    else:
        checks.append({"id": "unseen_vs_weather_only", "label": "Terrain model against weather only, at sites it never saw", "state": "unavailable", "interval": None, "unit": ""})
    states = [k["state"] for k in checks]
    if all(s == "pass" for s in states):
        status, plain = "supported", "The terrain model beats the raw forecast, adds skill over weather alone, and still adds skill at sites it never saw."
    elif "worse" in states:
        status, plain = "not_supported", "At least one comparison favours the simpler model. The terrain features may mostly be standing in for site climatology."
    else:
        status, plain = "inconclusive", "The intervals do not separate the terrain model from the simpler ones. More seasons or sites are needed."
    return {"status": status, "checks": checks, "context": {"terrain_vs_site_effects": c["terrain_vs_site_effects"]["delta_brier_95pct"]}, "min_events": min_events, "plain": plain}
