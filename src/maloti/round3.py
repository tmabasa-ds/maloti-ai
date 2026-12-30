"""Round 3 inputs and scoring, as written down in docs/ROUND_3_DESIGN.md before any score was computed.

Everything here is known when the forecast for target day D is made: satellite looks from day D-lag or earlier, and forecasts
from runs up to the one that covers D.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from maloti import practice
from maloti.dataset import label
from maloti.evaluation import km_between
from maloti.protocol import Protocol
from maloti.schemas import ContractError, validate_observations

FADE_DEGREE_DAYS = 5.0
SNOW_DAY_MM = 2.0
NEAR_KM, NEAR_DAYS = 30.0, 3.0
SHARE = {"strict": "snow_pixel_share", "wide": "snow_pixel_share_ndsi10"}
AQUA_FROM = 2003
MID = ("snow_mid_mm", "thaw_mid", "snow_mid_days")  # a run's whole days between its first and the target morning

WIDE = ["wide_share", "wide_share_log", "wide_share_x_age"]
SINCE = ["since_snow_log", "since_thaw", "since_snow_days", "look_left", "wide_left"]
GRID_SINCE = [f"grid_{c}" for c in SINCE]  # the same sums at the height of the forecast model's own ground
NEAR = ["near_share", "near_wide"]
AQUA = ["aqua_seen", "aqua_age", "aqua_share", "aqua_wide", "aqua_wide_log"]
EXTRA = {"maloti_wide_look": practice.ROUND_2["maloti"] + WIDE,
         "maloti_since_look": practice.ROUND_2["maloti"] + SINCE,
         "maloti_near_look": practice.ROUND_2["maloti"] + NEAR,
         "maloti_aqua_look": practice.ROUND_2["maloti"] + AQUA,
         "satellite_3": practice.ROUND_2["satellite"] + WIDE + NEAR,
         "maloti_3": practice.ROUND_2["maloti"] + WIDE + SINCE + NEAR,
         "maloti_3_aqua": practice.ROUND_2["maloti"] + WIDE + SINCE + NEAR + AQUA}
# Like-for-like rivals for the chosen model, added after round 3 was scored: each sees every satellite input that it sees.
CHOSEN, SATELLITE_ONLY, NO_TERRAIN = "maloti_3_aqua", "satellite_3_aqua", "no_terrain_3_aqua"
FAIR = {CHOSEN: EXTRA[CHOSEN], SATELLITE_ONLY: EXTRA["satellite_3"] + AQUA, NO_TERRAIN: practice.ROUND_2["satellite_weather"] + WIDE + GRID_SINCE + NEAR + AQUA}


def distances(sites: pd.DataFrame) -> np.ndarray:
    lat, lon = sites.latitude.to_numpy(), sites.longitude.to_numpy()
    return np.array([[km_between(a, b, c, d) for c, d in zip(lat, lon, strict=True)] for a, b in zip(lat, lon, strict=True)])


def _grid(obs: pd.DataFrame, column: str, days: pd.DatetimeIndex, sites: pd.Index) -> pd.DataFrame:
    return obs.pivot(index="date", columns="site_id", values=column).reindex(index=days, columns=sites)


def _last(values: pd.DataFrame, lag: int, max_age: int) -> tuple[np.ndarray, np.ndarray]:
    """Newest value from day D-lag or earlier within the allowed age, and its age in days (nan when there is none)."""
    n = np.arange(len(values), dtype=float)[:, None]
    seen = pd.DataFrame(np.where(values.notna(), n, np.nan), index=values.index, columns=values.columns)
    last, when = (x.ffill(limit=max_age - 1).shift(lag).to_numpy() for x in (values, seen))
    return last, n - when


def _shares(obs: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """Snow share of the clear ground at both thresholds; nan on mornings that are not clear enough."""
    ep = proto["endpoint"]
    o = validate_observations(obs, ep["ndsi_snow_min"])
    clear = pd.notna(label(o, "snow_pixel_share", ep))
    ground = o.valid_fraction.where(clear & (o.valid_fraction > 0))
    return o[["site_id", "date"]].assign(**{k: o[c] / ground for k, c in SHARE.items()})


def since(per_day: np.ndarray, final: np.ndarray, age: np.ndarray, lead: int = 1) -> np.ndarray:
    """Sum over runs from the look day to the run behind D, plus that run's last 6 hours. Row t holds the run issued on day t-lead.
    With a longer lead, `final` must also hold that run's whole days between its first and the target morning."""
    n, m = per_day.shape
    total = np.vstack([np.zeros((1, m)), np.nancumsum(per_day, axis=0)])
    t = np.arange(n)[:, None]
    start = np.clip(t - age + lead, 0, None).astype(int)  # the run issued on look day L sits in row L+lead
    return total[t + 1, np.arange(m)] - np.take_along_axis(total, start, axis=0) + np.nan_to_num(final)


def one_winter(shares: pd.DataFrame, weather: pd.DataFrame, sites: pd.DataFrame, lag: int, max_age: int, aqua: pd.DataFrame | None, lead: int = 1) -> pd.DataFrame:
    """Every round 3 input for one winter, for every site and every day that has a forecast."""
    ids = pd.Index(sites.site_id)
    days = pd.date_range(min(shares.date.min(), weather.date.min()), max(shares.date.max(), weather.date.max()))
    none = float(lag + max_age)
    strict, age = _last(_grid(shares, "strict", days, ids), lag, max_age)
    wide, _ = _last(_grid(shares, "wide", days, ids), lag, max_age)
    has = ~np.isnan(age)
    age_f = np.where(has, age, none)
    s0, w0 = np.nan_to_num(strict), np.nan_to_num(wide)

    def since_look(height: str, prefix: str = "") -> dict:
        w = {c: _grid(weather, f"{height}_{c}", days, ids).to_numpy() for c in ("snow_24h_mm", "snow_last_6h_mm", "thaw_24h", "thaw_last_6h", *(MID if lead > 1 else ()))}
        w = {c: 0.0 for c in MID} | w
        thaw = since(w["thaw_24h"], w["thaw_last_6h"] + w["thaw_mid"], age_f, lead)
        left = np.exp(-thaw / FADE_DEGREE_DAYS)
        return {f"{prefix}since_snow_log": np.log1p(since(w["snow_24h_mm"], w["snow_last_6h_mm"] + w["snow_mid_mm"], age_f, lead)), f"{prefix}since_thaw": thaw,
                f"{prefix}since_snow_days": since((w["snow_24h_mm"] >= SNOW_DAY_MM).astype(float), (w["snow_last_6h_mm"] >= SNOW_DAY_MM).astype(float) + w["snow_mid_days"], age_f, lead),
                f"{prefix}look_left": s0 * left, f"{prefix}wide_left": w0 * left}

    km = distances(sites)
    near = np.exp(-km / NEAR_KM) * ~np.eye(len(ids), dtype=bool)
    weight = np.where(has, np.exp(-(age_f - lag) / NEAR_DAYS), 0)
    total = weight @ near
    safe = np.where(total > 1e-9, total, 1)
    out = {"wide_share": w0, "wide_share_log": np.log(w0 + 0.01), "wide_share_x_age": w0 * age_f,
           "near_share": (s0 * weight) @ near / safe, "near_wide": (w0 * weight) @ near / safe,
           **since_look("site"), **since_look("grid", "grid_")}
    if aqua is None or aqua.empty:
        zero = np.zeros_like(s0)
        out |= {"aqua_seen": zero, "aqua_age": zero + none, "aqua_share": zero, "aqua_wide": zero, "aqua_wide_log": np.log(zero + 0.01)}
    else:
        a_strict, a_age = _last(_grid(aqua, "strict", days, ids), lag, max_age)
        a_wide = np.nan_to_num(_last(_grid(aqua, "wide", days, ids), lag, max_age)[0])
        out |= {"aqua_seen": (~np.isnan(a_age)).astype(float), "aqua_age": np.where(np.isnan(a_age), none, a_age), "aqua_share": np.nan_to_num(a_strict),
                "aqua_wide": a_wide, "aqua_wide_log": np.log(a_wide + 0.01)}
    d = pd.DataFrame({"date": np.repeat(days, len(ids)), "site_id": np.tile(ids, len(days)), **{k: v.ravel() for k, v in out.items()}})
    return d[d.date.isin(weather.date.unique())]


def table(sites: pd.DataFrame, obs: pd.DataFrame, features: pd.DataFrame, proto: Protocol, rule: str, aqua: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per site and forecast day, clear or not. `y` is the Terra label under `rule`, nan when Terra did not see enough ground."""
    obs = obs.assign(date=pd.to_datetime(obs.date))
    first_sealed = min(s.test_year for s in proto.stages)
    for f in (obs, features, *([] if aqua is None else [aqua.assign(date=pd.to_datetime(aqua.date))])):
        if f.date.dt.year.max() >= first_sealed:
            raise ContractError("Sealed test winters must not be in the development data")
    lag, max_age = proto.image_lag_days(proto.lead_days_primary), proto["persistence"]["max_age_days"]
    shares = _shares(obs, proto)
    aq = None if aqua is None else _shares(aqua, proto)
    parts = [one_winter(g, features[features.date.dt.year == w], sites, lag, max_age, None if aq is None or w < AQUA_FROM else aq[aq.date.dt.year == w], proto.lead_days_primary)
             for w, g in shares.groupby(shares.date.dt.year)]
    base = practice.table(sites, obs, features, proto, share=SHARE[rule], keep_unseen=True)
    d = base.merge(pd.concat(parts, ignore_index=True), on=["site_id", "date"], how="left", validate="1:1")
    if d[sorted({c for cols in (*EXTRA.values(), *FAIR.values()) for c in cols})].isna().any().any():
        raise ContractError("Missing round 3 inputs; no imputation")
    return d


def referee(p: pd.DataFrame, sentinel: pd.DataFrame, min_clear: float = 0.7, min_share: float = 0.05) -> pd.DataFrame:
    """Predictions with `y` replaced by what Sentinel-2 saw, on mornings it saw enough ground."""
    s = sentinel[sentinel.valid_fraction >= min_clear].assign(date=lambda f: pd.to_datetime(f.date))
    m = p.drop(columns="y").merge(s[["site_id", "date", "snow_share"]], on=["site_id", "date"], validate="1:1")
    return m.assign(y=(m.snow_share >= min_share).astype(int)).reset_index(drop=True)


def chance_of_yes(p: pd.DataFrame, model: str, rivals: list[str], test_winters: int, draws: int, seed: int, worlds: int = 400, block_days: int = 7) -> float:
    """How often a test on that many winters would show the model clearly ahead of every rival at once, replayed on the winters in `p`.
    Same recipe as practice.power: whole-week blocks, all sites together."""
    rng = np.random.default_rng(seed)
    err = pd.DataFrame({n: (p[n] - p.y) ** 2 for n in (model, *rivals)}).assign(winter=p.winter, week=p.date.dt.day_of_year // block_days)
    by = {w: g.groupby("week")[[model, *rivals]].sum().to_numpy() for w, g in err.groupby("winter")}
    wins = 0
    for _ in range(worlds):
        b = np.vstack([by[w] for w in rng.choice(list(by), size=test_winters, replace=False)])
        s = b[rng.integers(len(b), size=(draws, len(b)))].sum(axis=1)
        wins += (np.quantile(s[:, 1:] - s[:, :1], 0.025, axis=0) > 0).all()
    return wins / worlds
