"""GenCast and WeatherNext 2 as rivals, as docs/GENCAST_2_DESIGN.md says: every forecast brought to the same five 6-hour periods, and ranges that draw weeks."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.schemas import ContractError

KINDS = {"fgn": (6, 12, 18, 24, 30), "gencast_00": (12, 24, 36), "gencast_06": (12, 24)}


def _periods(rain: list, temp: dict, hours: tuple) -> dict:
    """Rain of the five periods, and temperature at 6 to 30 hours on a straight line between `hours` (held level before the first)."""
    at = np.array([6, 12, 18, 24, 30])
    share = np.array([np.interp(at, hours, np.eye(len(hours))[k]) for k in range(len(hours))])
    t = np.stack([temp[h] for h in hours], axis=2)
    return {"precip": np.stack(rain, axis=2), "temp": np.einsum("rmhij,hs->rmsij", t, share)}


def rival(f: dict, kind: str) -> dict:
    """A 12-hour forecast [run, member, step, lat, lon] as five 6-hour periods. `f["runs"]` are days, whatever the hour of the run."""
    p, t = f["precip"], f["temp"]
    if p.shape[2] != len(KINDS[kind]):
        raise ContractError(f"{kind}: {p.shape[2]} steps, expected {len(KINDS[kind])}")
    if kind == "fgn":
        return f
    half = lambda k: p[:, :, k] / 2  # noqa: E731
    if kind == "gencast_00":
        g = _periods([half(0), half(0), half(1), half(1), half(2)], {12: t[:, :, 0], 24: t[:, :, 1], 36: t[:, :, 2]}, (12, 24, 36))
    else:
        g = _periods([0 * half(0), half(0), half(0), half(1), half(1)], {18: t[:, :, 0], 30: t[:, :, 1]}, (18, 30))
    return {"runs": f["runs"], **g}


def thin(f: dict, kind: str) -> dict:
    """A 6-hour forecast made as coarse as `kind`, so that a model taught by it knows only what the rival can tell. Hours 30 to 36 come from the next day's run."""
    if kind == "fgn":
        return f
    p, t, runs = f["precip"], f["temp"], pd.DatetimeIndex(f["runs"])
    half = lambda a, b: (a + b) / 2  # noqa: E731
    if kind == "gencast_06":
        a, b = half(p[:, :, 1], p[:, :, 2]), half(p[:, :, 3], p[:, :, 4])
        return {"runs": f["runs"], **_periods([0 * a, a, a, b, b], {18: t[:, :, 2], 30: t[:, :, 4]}, (18, 30))}
    p36, t36 = p[:, :, 4].copy(), t[:, :, 4].copy()
    follows = np.flatnonzero((runs[1:] - runs[:-1]).days == 1)
    p36[follows], t36[follows] = p[follows + 1, :, 1], t[follows + 1, :, 1]
    a, b, c = half(p[:, :, 0], p[:, :, 1]), half(p[:, :, 2], p[:, :, 3]), half(p[:, :, 4], p36)
    return {"runs": f["runs"], **_periods([a, a, b, b, c], {12: t[:, :, 1], 24: t[:, :, 3], 36: t36}, (12, 24, 36))}


def compare(p: pd.DataFrame, model: str, against: str, draws: int, seed: int) -> dict:
    """Share of the rival's Brier error that `model` removes. The range draws winters, then whole weeks within each drawn winter."""
    week = (p.date.dt.day_of_year - 121) // 7
    e = pd.DataFrame({"winter": p.winter, "week": week, "a": (p[against] - p.y) ** 2, "m": (p[model] - p.y) ** 2}).groupby(["winter", "week"]).sum()
    by, rng = [g.to_numpy() for _, g in e.groupby("winter")], np.random.default_rng(seed)
    within = np.stack([b[rng.integers(len(b), size=(draws * len(by), len(b)))].sum(axis=1) for b in by])
    pick = rng.integers(len(by), size=(draws, len(by)))
    s = within[pick, np.arange(draws * len(by)).reshape(draws, len(by))].sum(axis=1)
    total, rest = np.array([b.sum(axis=0) for b in by]), e.drop((e.a - e.m).idxmax()).sum()
    return {"model": model, "against": against, "skill": float(1 - total[:, 1].sum() / total[:, 0].sum()), "skill_95pct": [float(v) for v in np.quantile(1 - s[:, 1] / s[:, 0], [0.025, 0.975])],
            "winters_better": int((total[:, 1] < total[:, 0]).sum()), "winters": len(by), "without_best_week": float(1 - rest.m / rest.a),
            "by_winter": {int(w): float(1 - b[1] / b[0]) for (w, _), b in zip(e.groupby("winter"), total, strict=True)}}
