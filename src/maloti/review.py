"""The hostile review of 29 December 2026 (docs/HOSTILE_REVIEW.md): a tougher forecast rival, ranges that allow for few storms as well as
few winters, and how the model does when images come late or from one satellite."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti import practice
from maloti.mountain import FEATURES
from maloti.protocol import Protocol

# Everything NOAA's forecast says at the site's real height, plus height, slope, aspect and season. No satellite input at all.
TERRAIN_RIVAL = "noaa_terrain_wide"
RIVAL_COLUMNS = {TERRAIN_RIVAL: [f"site_{f}" for f in FEATURES] + ["site_snow_log", "gefs_swe_log", "elevation_m", *practice.SHAPE, *practice.SEASON]}


def late(proto: Protocol, days: int) -> Protocol:
    """The same plan with every satellite image arriving `days` later."""
    raw = {**proto.raw, "persistence": {**proto.raw["persistence"], "image_lag_after_run_day": proto.raw["persistence"]["image_lag_after_run_day"] + days}}
    return Protocol(raw=raw)


def compare(p: pd.DataFrame, model: str, against: str, draws: int, seed: int) -> dict:
    """Share of the rival's Brier error that `model` removes. The range draws winters, then days within each drawn winter, because one
    storm fills many sites on the same day: drawing winters alone gives ranges that are too narrow when there are only four."""
    day = pd.DataFrame({"winter": p.winter, "date": p.date, "a": (p[against] - p.y) ** 2, "m": (p[model] - p.y) ** 2}).groupby(["winter", "date"]).sum()
    by = [g.to_numpy() for _, g in day.groupby("winter")]
    rng = np.random.default_rng(seed)
    within = np.stack([b[rng.integers(len(b), size=(draws * len(by), len(b)))].sum(axis=1) for b in by])  # [winter, draw, a and m]
    pick = rng.integers(len(by), size=(draws, len(by)))
    s = within[pick, np.arange(draws * len(by)).reshape(draws, len(by))].sum(axis=1)
    total = np.array([b.sum(axis=0) for b in by])
    return {"model": model, "against": against, "skill": float(1 - total[:, 1].sum() / total[:, 0].sum()),
            "skill_95pct": [float(v) for v in np.quantile(1 - s[:, 1] / s[:, 0], [0.025, 0.975])],
            "winters_better": int((total[:, 1] < total[:, 0]).sum()), "winters": len(by), "days": len(day)}


def calls(p: pd.DataFrame, model: str, at: float = 0.5) -> dict:
    """Saying snow at a chance of `at` or more: how often that was right, and the share of snowy mornings it caught."""
    said, snow = p[model] >= at, p.y == 1
    return {"called": int(said.sum()), "right": float(snow[said].mean()), "caught": float(said[snow].mean())}
