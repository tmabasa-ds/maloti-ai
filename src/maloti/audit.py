"""Label-safe data audit. Coverage and cloud statistics use every year. Event counts and rates use development years only,
so reading the audit cannot reveal how a sealed test season turned out."""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.protocol import Protocol


def _sum_or_nan(s: pd.Series) -> float:
    return float(s.sum(min_count=1)) if s.notna().any() else float("nan")


def storm_visibility(d: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """How often the satellite is blind when snow is forecast. Storm days are defined by the forecast, never by the label, so this
    is safe to compute for sealed seasons. If storm days are much cloudier than calm days, the label mostly sees snow that outlasts storms."""
    ep = proto["endpoint"]
    z = d[["site_id", "date", "year", "valid_fraction", "snowfall_cm"]].copy()
    z["clear"] = z.valid_fraction.ge(ep["valid_fraction_min"])
    z["storm"] = z.snowfall_cm.ge(ep["storm_forecast_snowfall_cm"])
    ahead = ep["storm_seen_within_days"]
    clear_days = set(zip(z.site_id[z.clear], z.date[z.clear], strict=True))
    z["seen_soon"] = [any((s, t + pd.Timedelta(days=k)) in clear_days for k in range(ahead + 1)) for s, t in zip(z.site_id, z.date, strict=True)]
    rows = []
    for year, g in z.groupby("year"):
        st, calm = g[g.storm], g[~g.storm & g.snowfall_cm.notna()]
        rows.append({"year": int(year), "storm_site_days": int(len(st)), "clear_share_storm": float(st.clear.mean()) if len(st) else float("nan"),
                     "clear_share_calm": float(calm.clear.mean()) if len(calm) else float("nan"),
                     "storm_seen_within_days": ahead, "storm_seen_share": float(st.seen_soon.mean()) if len(st) else float("nan")})
    return pd.DataFrame(rows)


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
    out["storm_visibility"] = storm_visibility(d, proto)
    return out
