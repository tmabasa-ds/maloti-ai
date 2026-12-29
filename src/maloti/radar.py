"""Sentinel-1 radar at the study sites, as written down in docs/RADAR_1_DESIGN.md before any score was computed."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

RADAR = [f"{b}_{s}" for b in ("vv", "vh") for s in ("mean", "p10", "p25", "p50", "p75", "p90", "drop2", "drop3")] + ["both_drop2"]
SEEN_MIN = 0.5  # share of the box a pass must cover


def load(folder: Path, sites: pd.DataFrame, years: tuple) -> tuple[pd.DataFrame, np.ndarray]:
    """One row per site, day and orbit, with its box [vv or vh, row, column] in decibels. Neighbouring tiles of one pass are joined."""
    if max(years) >= 2025:
        raise ValueError("Test winters must not be read")
    rows, boxes = [], []
    for y in years:
        z = np.load(folder / f"boxes_{y}.npz")
        t = pd.to_datetime(z["time"]).tz_localize(None)
        d = pd.DataFrame({"site_id": sites.site_id.to_numpy()[z["site"]], "date": (t + pd.Timedelta(hours=2)).normalize(), "orbit": z["orbit"]})
        box = z["box"].astype("float32")
        for key, at in d.groupby(["site_id", "date", "orbit"]).indices.items():
            b = box[at[0]] if len(at) == 1 else np.where(np.isfinite(box[at]), box[at], -np.inf).max(axis=0)
            rows.append(key)
            boxes.append(np.where(np.isfinite(b), b, np.nan))
    return pd.DataFrame(rows, columns=["site_id", "date", "orbit"]), np.stack(boxes)


def changes(d: pd.DataFrame, box: np.ndarray) -> pd.DataFrame:
    """Change of every cell from its own median in the other winters on the same orbit, summed up over the box."""
    winter, parts = d.date.dt.year.to_numpy(), []
    for _, at in d.groupby(["site_id", "orbit"]).indices.items():
        for w in np.unique(winter[at]):
            mine, others = at[winter[at] == w], at[winter[at] != w]
            if len(others) < 5:
                continue
            with np.errstate(all="ignore"):
                delta = box[mine] - np.nanmedian(box[others], axis=0)
            for i, x in zip(mine, delta, strict=True):
                ok = np.isfinite(x).all(axis=0)
                if ok.mean() < SEEN_MIN:
                    continue
                v = x[:, ok]
                f = [s for b in v for s in (b.mean(), *np.percentile(b, [10, 25, 50, 75, 90]), (b <= -2).mean(), (b <= -3).mean())]
                parts.append((i, *f, (v <= -2).all(axis=0).mean()))
    f = pd.DataFrame(parts, columns=["i", *RADAR]).set_index("i")
    return d.join(f, how="inner").sort_values(["date", "site_id"]).drop_duplicates(["site_id", "date"], ignore_index=True)


def either_side(read: pd.DataFrame, within: int = 2) -> pd.DataFrame:
    """For every site-day: was there a clear view, the last clear reading before and the next one after (1 to `within` days away)."""
    parts = []
    for _, g in read.groupby(read.date.dt.year):
        days = pd.date_range(g.date.min(), g.date.max())
        y = g.pivot(index="date", columns="site_id", values="y").reindex(days)
        cols = {"today": y, "before": y.ffill(limit=within - 1).shift(1), "after": y.bfill(limit=within - 1).shift(-1), "tomorrow": y.shift(-1)}
        parts.append(pd.DataFrame({k: v.rename_axis(index="date").stack(future_stack=True) for k, v in cols.items()}).reset_index())
    return pd.concat(parts, ignore_index=True)


def cutoff(bare: np.ndarray, false_alarms: float = 0.05) -> float:
    """The chance above which no more than `false_alarms` of bare cases fall."""
    return float(np.quantile(bare, 1 - false_alarms, method="higher"))
