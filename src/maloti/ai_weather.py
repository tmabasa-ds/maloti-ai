"""AI and physics weather forecasts compared on Maloti snow, as docs/AI_WEATHER_1_DESIGN.md says.

Every forecast is turned into snow at a site's real height by one rule, and into a chance by one curve, always fitted on other winters
(or, for a forecast with a single winter, other months) than the one scored.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from maloti import mountain, practice, snowfall
from maloti.protocol import Protocol
from maloti.providers import ai_weather as archive
from maloti.providers import gefs
from maloti.schemas import ContractError

NONE_ABOVE_C = 3.0  # all snow at 0 C or colder, none from here up, on the temperature at the site's real height
KEY = snowfall.KEY


def load(path: Path, test_winters: bool = False) -> dict:
    """{runs, precip, temp, and dew or q if held}, arrays [run, member, period, lat, lon]. A run that is absent is missing throughout."""
    if Path(path).name.startswith("gefs_"):
        meta, f = gefs.load_season(path)
        gone = pd.to_datetime(meta.get("incomplete_runs", []))
        out = {"precip": f["precip"], "temp": f["temp"], ("dew" if meta["hum_kind"] == "dewpoint" else "spec"): f["hum"]}
    else:
        with np.load(path) as z:
            meta = json.loads(str(z["meta"]))
            out = {k: z[k].astype(float) for k in ("precip", "temp", "dew", "q") if k in z}
        gone = pd.to_datetime(meta["absent"])
        out = {k: v[:, None] if v.ndim == (6 if k == "q" else 5) - 1 else v for k, v in out.items()}
    out["precip"] = np.clip(out["precip"], 0, None)
    runs = pd.to_datetime(meta["runs"])
    if runs.year.max() >= 2025 and not test_winters:
        raise ContractError("Sealed test winters must not be read")
    for v in out.values():
        v[runs.isin(gone)] = np.nan
    return {"runs": runs, **out}


def scatter(temp: np.ndarray, ground: np.ndarray) -> float:
    """Cell-to-cell scatter (K) of the mean temperature moved to sea level with `ground`, after a plane in latitude and longitude."""
    t = (np.nanmean(temp, axis=tuple(range(temp.ndim - 2))) + mountain.LAPSE_K_PER_M * ground).ravel()
    y, x = np.meshgrid(gefs.LATS, gefs.LONS, indexing="ij")
    a = np.column_stack([np.ones(t.size), y.ravel(), x.ravel()])
    return float((t - a @ np.linalg.lstsq(a, t, rcond=None)[0]).std())


def to_sites(f: dict, ground: np.ndarray, sites: pd.DataFrame, wet_bulb: bool = False) -> pd.DataFrame:
    """One row per site and target day: snow in the run (mm of water) and a snowpack carried from the same forecasts."""
    w, sea, height = mountain.bilinear(sites), mountain.LAPSE_K_PER_M * ground, sites.elevation_m.to_numpy()
    at = lambda v: np.einsum("rmpij,sij->rmps", v, w)  # noqa: E731
    rain, t = at(f["precip"]), at(f["temp"] + sea) - 273.15 - mountain.LAPSE_K_PER_M * height
    if wet_bulb:
        low = np.einsum("sij,ij->s", w, ground)
        e = at(vapour(f, ground)) * mountain.pressure_hpa(height) / mountain.pressure_hpa(low)
        rh = np.clip(100 * e / mountain.vapour_pressure_hpa(t), 0, 100)
        share = mountain.snow_share(mountain.wet_bulb_c(t, rh))
    else:
        share = np.clip((NONE_ABOVE_C - t) / NONE_ABOVE_C, 0, 1)
    snow, melt = rain * share, mountain.MELT_MM_PER_DEGREE_DAY * np.clip(t, 0, None) / 4
    day = [np.nan_to_num(v) for v in (snow[:, :, :4].sum(2).mean(1), melt[:, :, :4].sum(2).mean(1), snow[:, :, 4].mean(1), melt[:, :, 4].mean(1))]
    total = snow.sum(2).mean(1)
    pack = np.where(np.isnan(total), np.nan, mountain.snowpack(*day))
    n = len(sites)
    return pd.DataFrame({"site_id": np.tile(sites.site_id.to_numpy(), len(f["runs"])), "date": np.repeat(f["runs"] + pd.Timedelta(days=1), n),
                         "snow_mm": total.ravel(), "snow_log": np.log1p(total).ravel(), "pack_log": np.log1p(pack).ravel()})


def vapour(f: dict, ground: np.ndarray) -> np.ndarray:
    """Vapour pressure (hPa) at the model's own ground."""
    if "dew" in f:
        return mountain.vapour_pressure_hpa(f["dew"] - 273.15)
    p = mountain.pressure_hpa(ground)
    if "spec" in f:
        q = f["spec"]
    else:  # GraphCast: between the two pressure levels around the ground. A few lowland cells, far from any site, lie below the last level: take that level.
        p, true = np.clip(p, archive.LEVELS[0], archive.LEVELS[-1] - 0.01), p
        levels, q = np.array(archive.LEVELS, float), np.zeros(f["precip"].shape)
        for k in range(len(levels) - 1):
            lo, hi = levels[k], levels[k + 1]
            inside = (p >= lo) & (p < hi)
            x = np.where(inside, (p - lo) / (hi - lo), 0)
            q = q + inside * ((1 - x) * f["q"][:, :, :, k] + x * f["q"][:, :, :, k + 1])
        p = true
    return q * p / (0.622 + 0.378 * q)


def daily(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Site-days on which every forecast exists, columns named source_input."""
    d = None
    for name, t in tables.items():
        t = t.rename(columns={c: f"{name}_{c}" for c in t if c not in KEY})
        d = t if d is None else d.merge(t, on=KEY, validate="1:1")
    d = d.dropna().sort_values(KEY, ignore_index=True)
    d["winter"] = d.date.dt.year
    return d


def held_out(d: pd.DataFrame, train: pd.DataFrame, scored: pd.DataFrame, inputs: dict[str, list[str]], proto: Protocol, by: str = "winter") -> pd.DataFrame:
    """Chances for the windows `scored`, each group (winter, or month) from curves fitted on windows of `train` that touch no part of it."""
    w, row, which = snowfall.days_of(scored, d)
    group = w.winter if by == "winter" else w.closed.dt.month
    out = w.assign(y=w.fell, date=w.closed)
    unit = lambda s: s.dt.year if by == "winter" else s.dt.month  # noqa: E731
    for name, cols in inputs.items():
        x, p = d[cols].to_numpy("float32"), np.full(len(row), np.nan)
        for g in sorted(group.unique()):
            t, r, k = snowfall.days_of(train[(unit(train.opened) != g) & (unit(train.closed) != g)], d)
            at = (group == g).to_numpy()[which]
            p[at] = snowfall.fit(x[r], k, t.fell.to_numpy(), "linear", proto).predict_proba(x[row[at]])[:, 1]
        out[name] = snowfall.join(p, which, len(w))
    for c in d:
        if c.endswith("_snow_mm"):
            out[c] = np.bincount(which, d[c].to_numpy()[row], len(w))
    return out


def cover(d: pd.DataFrame, y: pd.DataFrame, inputs: dict[str, list[str]], proto: Protocol, train: tuple = ()) -> pd.DataFrame:
    """Snow cover chances on clear mornings. With `train`, those winters fit the curve for all others; without, each is held out in turn."""
    t = d.merge(y[[*KEY, "y"]].dropna(), on=KEY).astype({"y": int})
    out = t[[*KEY, "winter", "y"]].copy()
    for name, cols in inputs.items():
        out[name] = np.nan
        for g in [w for w in sorted(t.winter.unique()) if w not in train]:
            fit = t[t.winter.isin(train) if train else t.winter != g]
            at = t.winter == g
            out.loc[at, name] = practice.build("seasonal", proto).fit(fit[cols], fit.y).predict_proba(t.loc[at, cols])[:, 1]
    return out[out[list(inputs)].notna().all(axis=1)].reset_index(drop=True)


def report(p: pd.DataFrame, pairs: list[tuple[str, str]], proto: Protocol, ranks: bool = True) -> dict:
    u = proto["uncertainty"]
    names = list(dict.fromkeys(n for q in pairs for n in q))
    out = {"n": len(p), "snow": int(p.y.sum()), "dates": int(p[p.y == 1].date.nunique()), "winters": sorted(int(w) for w in p.winter.unique()),
           "error": {n: float(((p[n] - p.y) ** 2).mean()) for n in names}, "expected": {n: float(p[n].sum()) for n in names}, "gain": []}
    if ranks:
        out["ranking"] = {c[: -len("_snow_mm")]: float(roc_auc_score(p.y, p[c])) for c in p if c.endswith("_snow_mm")}
    for a, b in pairs:
        g = snowfall.gain(p, a, b, u["bootstrap_draws"], u["seed"])
        hi = max(g["skill_95pct"][1], g["skill_95pct_weeks"][1])
        one = len(out["winters"]) == 1  # a single winter can't be resampled
        g |= {"clear": bool(g["clear"] and not one), "clearly_worse": bool(hi < 0 and not one)}
        out["gain"].append(g)
    out["by_winter"] = [{"winter": int(w), "n": len(g), "snow": int(g.y.sum()), "error": {n: float(((g[n] - g.y) ** 2).mean()) for n in names}} for w, g in p.groupby("winter")]
    return out
