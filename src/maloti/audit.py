"""Label-safe data audit. Coverage and cloud statistics use every year. Event counts and rates use development years only,
so reading the audit cannot reveal how a sealed test season turned out."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.protocol import Protocol


def _sum_or_nan(s: pd.Series) -> float:
    return float(s.sum(min_count=1)) if s.notna().any() else float("nan")


def audit_tables(d: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> dict[str, pd.DataFrame]:
    d = d.copy()
    vmin = proto["endpoint"]["valid_fraction_min"]
    d["month"] = d.date.dt.month
    d["clear"] = d.valid_fraction.ge(vmin)
    visible = d.year.isin(proto.development_years)
    d["y_visible"] = d.y.where(d.eligible & visible)
    q1, q2 = sites.elevation_m.quantile([1 / 3, 2 / 3])
    d["elevation_band"] = np.select([d.elevation_m <= q1, d.elevation_m <= q2], ["low", "mid"], "high")
    d["forecast_snowfall_bin"] = pd.cut(d.snowfall_cm, [-np.inf, 0, 1, 5, np.inf], labels=["0", "0-1", "1-5", ">5"])
    agg = dict(rows=("site_id", "size"), mean_valid_fraction=("valid_fraction", "mean"), clear_share=("clear", "mean"), eligible_share=("eligible", "mean"),
               development_events=("y_visible", _sum_or_nan), development_event_rate=("y_visible", "mean"))
    out = {}
    for name, keys in [("site_month", ["site_id", "month"]), ("elevation_month", ["elevation_band", "month"]), ("forecast_snowfall", ["forecast_snowfall_bin"]),
                       ("year", ["year"])]:
        out[name] = d.groupby(keys, observed=True).agg(**agg).reset_index()
    cov = d.groupby("year").agg(total=("site_id", "size"), clear=("clear", "sum"), eligible=("eligible", "sum"), weather_missing=("weather_missing", "sum")).reset_index()
    cov["labels_visible"] = cov.year.isin(proto.development_years)
    out["coverage"] = cov
    return out
