"""VIIRS successor label and the MODIS-to-VIIRS crosswalk.

MODIS on Terra and Aqua is being switched off from late 2026, so the 2027 season needs another label. Earth Engine does not carry the
VIIRS snow product, so the route is NASA AppEEARS point sampling: `viirs-points` writes a grid of points inside each site buffer at the
375 m VIIRS spacing, AppEEARS returns one row per point and day, and `viirs-aggregate` turns that into the same observation table the
MODIS export produces. `crosswalk` then checks the pre-registered handover rule on seasons both sensors saw.

Column names in AppEEARS output differ by product version. They are matched by suffix and must be confirmed in the smoke test.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti.dataset import label
from maloti.protocol import Protocol
from maloti.schemas import ContractError, sensitivity_column, validate_observations, validate_sites

VIIRS_SPACING_M = 375.0
EARTH_M_PER_DEG = 111_320.0


def buffer_points(sites: pd.DataFrame, buffer_m: float, spacing_m: float = VIIRS_SPACING_M) -> pd.DataFrame:
    """Regular grid of sample points inside each site's circular buffer, in the column layout AppEEARS accepts for point requests."""
    sites = validate_sites(sites)
    n = int(buffer_m // spacing_m)
    offs = np.arange(-n, n + 1) * spacing_m
    dx, dy = np.meshgrid(offs, offs)
    inside = dx**2 + dy**2 <= buffer_m**2
    dx, dy = dx[inside], dy[inside]
    rows = []
    for s in sites.itertuples():
        lat = s.latitude + dy / EARTH_M_PER_DEG
        lon = s.longitude + dx / (EARTH_M_PER_DEG * np.cos(np.radians(s.latitude)))
        rows.append(pd.DataFrame({"ID": [f"{s.site_id}_{i:03d}" for i in range(len(lat))], "Category": s.site_id, "Latitude": lat.round(6), "Longitude": lon.round(6)}))
    return pd.concat(rows, ignore_index=True)


def _column(df: pd.DataFrame, suffix: str) -> str:
    hits = [c for c in df.columns if c.endswith(suffix)]
    if len(hits) != 1:
        raise ContractError(f"Expected one AppEEARS column ending in {suffix!r}, found {hits}")
    return hits[0]


def aggregate(points: pd.DataFrame, proto: Protocol, product: str) -> pd.DataFrame:
    """Per-point VIIRS values to one row per site and day: share of valid points and share of points that are valid and snow at each threshold.
    Valid means NDSI snow cover 0 to 100 and basic QA 0 or 1 (best or good), as in the MODIS export."""
    ep = proto["endpoint"]
    ndsi_col, qa_col = _column(points, "NDSI_Snow_Cover"), _column(points, "Basic_QA")
    p = points.rename(columns={"Category": "site_id", "Date": "date"})[["site_id", "date", ndsi_col, qa_col]].copy()
    p["date"] = pd.to_datetime(p.date, errors="raise").dt.normalize()
    ndsi = pd.to_numeric(p[ndsi_col], errors="coerce")
    valid = ndsi.between(0, 100) & pd.to_numeric(p[qa_col], errors="coerce").le(1)
    p["valid"] = valid.astype(float)
    p["snow"] = (valid & ndsi.ge(ep["ndsi_snow_min"] * 100)).astype(float)
    extra = {}
    for t in ep.get("ndsi_sensitivity", []):
        col = sensitivity_column(t)
        p[col] = (valid & ndsi.ge(t * 100)).astype(float)
        extra[col] = (col, "mean")
    g = p.groupby(["site_id", "date"]).agg(valid_fraction=("valid", "mean"), snow_pixel_share=("snow", "mean"), points=("valid", "size"), **extra).reset_index()
    g["date"] = g.date.dt.strftime("%Y-%m-%d")
    g["ndsi_threshold"] = ep["ndsi_snow_min"]
    g["product"] = product
    return g


def visible_years(proto: Protocol, stage_states: dict[str, str]) -> set[int]:
    """Years whose labels may be read: development years, and test years of stages already opened. Sealed seasons stay sealed."""
    years = set(proto.development_years)
    for s in proto.stages:
        if stage_states.get(s.name) == "opened":
            years.add(s.test_year)
    return years


def crosswalk(modis: pd.DataFrame, viirs: pd.DataFrame, proto: Protocol, stage_states: dict[str, str]) -> dict:
    """Agreement between MODIS and VIIRS labels on site-days both saw clearly, per year, against the protocol's handover rule."""
    ep, rule = proto["endpoint"], proto["satellite"]["successor"]
    m = validate_observations(modis, ep["ndsi_snow_min"])
    v = validate_observations(viirs, ep["ndsi_snow_min"])
    m["y"], v["y"] = label(m, "snow_pixel_share", ep), label(v, "snow_pixel_share", ep)
    j = m[["site_id", "date", "y"]].merge(v[["site_id", "date", "y"]], on=["site_id", "date"], suffixes=("_modis", "_viirs"), validate="1:1").dropna()
    j["year"] = j.date.dt.year
    open_years = visible_years(proto, stage_states)
    years, ok = [], True
    for year in rule["crosswalk_years"]:
        g = j[j.year == year]
        if year not in open_years:
            years.append({"year": year, "status": "sealed", "note": "test season not opened yet; its labels stay unread"})
            ok = False
            continue
        if g.empty:
            years.append({"year": year, "status": "no_overlap"})
            ok = False
            continue
        agree = float((g.y_modis == g.y_viirs).mean())
        gap = float(abs(g.y_modis.mean() - g.y_viirs.mean()))
        passes = agree >= rule["min_agreement"] and gap <= rule["max_event_rate_gap"]
        ok &= passes
        years.append({"year": year, "status": "pass" if passes else "fail", "site_days": int(len(g)), "agreement": agree,
                      "event_rate_modis": float(g.y_modis.mean()), "event_rate_viirs": float(g.y_viirs.mean()), "event_rate_gap": gap})
    return {"schema": "maloti.crosswalk/1", "protocol_sha256": proto.sha256, "successor": rule["product"], "first_season": rule["first_season"],
            "min_agreement": rule["min_agreement"], "max_event_rate_gap": rule["max_event_rate_gap"], "years": years,
            "handover": "allowed" if ok else "not_yet",
            "plain": ("VIIRS labels match MODIS closely enough to take over from the first successor season." if ok else
                      "The handover rule is not met yet. Either some seasons are still sealed or unexported, or the sensors disagree; "
                      "if they disagree, the protocol must be amended before the successor season is frozen.")}
