"""Snowfall 3, as docs/SNOWFALL_3_DESIGN.md says. Three things are new against `snowfall2`:

1. The air above the mountains is read (`air`): temperature, humidity and the freezing level at three heights, the wet-bulb temperature at the height of
   the site, and how strongly the wind pushes moist air up the slopes.
2. Every place has its own say (`SiteSteps`): how readily snow falls there and how long it lasts, learned from its own past winters and held close to
   the average place unless they insist.
3. The answers of the parts are averaged as odds, not as chances.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter
from scipy.optimize import minimize
from scipy.special import expit
from sklearn.ensemble import HistGradientBoostingClassifier

from maloti import mountain, snowfall, snowfall2
from maloti.protocol import Protocol
from maloti.providers import upper
from maloti.schemas import ContractError

KEY = snowfall.KEY
AIR = ["fl_margin", "fl_margin_max", "wbz_margin", "wbz_margin_max", "t_free", "wb_free", "wb_free_min", "T7", "T5", "T8", "R7", "R5", "R8", "U7", "V7", "U5", "V5", "U8", "V8", "Q7", "Q8",
       "lapse75", "lapse87", "R7max", "deep", *[f"{a}{level}_{n}" for n in ("near", "wide") for level in "78" for a in ("lift", "wetlift")], "lift7_local", "flux7"]
SHAPE_NOAA = ["elevation_m", "season_cos", "site_temp_min_c", "aspect_cos", "slope_deg", "site_wind_ms"]
SHAPE_PLAIN = ["elevation_m", "season_cos", "aspect_cos", "slope_deg"]
TREES = {"min_samples_leaf": 200, "learning_rate": 0.03, "max_iter": 200}
SPREAD = 0.4  # how far, in log-odds, a place may usually sit from the average one
RANGE = {"near": 0.7, "wide": 2.0}  # smoothing of NOAA's 0.25 degree ground, in cells, before its slope is taken


def _points(sites: pd.DataFrame) -> np.ndarray:
    """[site, lat, lon] weights on the 16 points of `upper`."""
    y, x = upper.LATS[0] - sites.latitude.to_numpy(), sites.longitude.to_numpy() - upper.LONS[0]
    i, j, n, w = y.astype(int), x.astype(int), np.arange(len(sites)), np.zeros((len(sites), len(upper.LATS), len(upper.LONS)))
    if min(i.min(), j.min()) < 0 or max(i.max(), j.max()) > len(upper.LATS) - 2:
        raise ContractError("A site lies outside the kept points")
    fy, fx = y - i, x - j
    w[n, i, j], w[n, i + 1, j], w[n, i, j + 1], w[n, i + 1, j + 1] = (1 - fy) * (1 - fx), fy * (1 - fx), (1 - fy) * fx, fy * fx
    return w


def _humidity(t: np.ndarray, q: np.ndarray, level: float) -> np.ndarray:
    return np.clip(100 * q * level / (0.622 + 0.378 * q) / mountain.vapour_pressure_hpa(t), 1, 100)


def air(v: np.ndarray, runs: pd.DatetimeIndex, sites: pd.DataFrame, ground: np.ndarray) -> pd.DataFrame:
    """`AIR` for every site and target day (the day after the run). `v` as in `providers.upper`, `ground` is NOAA's model ground on the 0.25 degree grid."""
    (t8, t7, t5), (_, z7, z5), (q8, q7, q5), (u8, u7, u5), (v8, v7, v5) = np.einsum("rflpij,sij->flrps", v, _points(sites))  # each [run, step, site]
    t8, t7, t5 = t8 - 273.15, t7 - 273.15, t5 - 273.15
    q8, q7, q5 = (np.maximum(q, 1e-6) for q in (q8, q7, q5))
    height = sites.elevation_m.to_numpy()
    z8 = z7 - 287 * (t7 + t8 + 546.3) / 2 / 9.81 * np.log(850 / 700)
    r8, r7, r5 = _humidity(t8, q8, 850), _humidity(t7, q7, 700), _humidity(t5, q5, 500)
    w8, w7, w5 = mountain.wet_bulb_c(t8, r8), mountain.wet_bulb_c(t7, r7), mountain.wet_bulb_c(t5, r5)

    def zero(low, mid, top):  # height at which it reaches 0 C
        return np.clip(np.where(mid > 0, z7 + (z5 - z7) * mid / np.maximum(mid - top, 0.1), z8 + (z7 - z8) * low / np.maximum(low - mid, 0.1)), 0, 6500)

    freezing, wet_freezing = zero(t8, t7, t5), zero(w8, w7, w5)
    up = np.clip((height[None, None] - z8) / (z7 - z8), 0, 1.5)
    wet = w8 + (w7 - w8) * up
    out = {"fl_margin": height - freezing.mean(1), "fl_margin_max": height - freezing.min(1), "wbz_margin": height - wet_freezing.mean(1), "wbz_margin_max": height - wet_freezing.min(1),
           "t_free": (t8 + (t7 - t8) * up).mean(1), "wb_free": wet.mean(1), "wb_free_min": wet.min(1), "R7max": r7.max(1), "deep": np.minimum(r7, r5).max(1)}
    means = {"T7": t7, "T5": t5, "T8": t8, "R7": r7, "R5": r5, "R8": r8, "U7": u7, "V7": v7, "U5": u5, "V5": v5, "U8": u8, "V8": v8, "Q7": q7 * 1e3, "Q8": q8 * 1e3,
             "lapse75": t7 - t5, "lapse87": t8 - t7, "flux7": np.hypot(u7, v7) * q7 * 1e3}
    near = mountain.bilinear(sites)
    for name, cells in RANGE.items():
        north, east = np.gradient(gaussian_filter(ground, cells, mode="nearest"), -27800.0, 24200.0)
        north, east = np.einsum("sij,ij->s", near, north), np.einsum("sij,ij->s", near, east)
        for level, uu, vv, q in (("7", u7, v7, q7), ("8", u8, v8, q8)):
            lift = uu * east + vv * north  # m/s that the wind climbs
            means |= {f"lift{level}_{name}": lift, f"wetlift{level}_{name}": np.maximum(lift, 0) * q * 1e3}
    facing, steep = np.arctan2(sites.aspect_sin.to_numpy(), sites.aspect_cos.to_numpy()), np.tan(np.radians(sites.slope_deg.to_numpy()))
    means["lift7_local"] = -(u7 * np.sin(facing) + v7 * np.cos(facing)) * steep
    out |= {k: x.mean(1) for k, x in means.items()}
    n = len(sites)
    return pd.DataFrame({"site_id": np.tile(sites.site_id.to_numpy(), len(runs)), "date": np.repeat(runs + pd.Timedelta(days=1), n), **{k: out[k].ravel() for k in AIR}})


def with_air(d: pd.DataFrame, a: pd.DataFrame) -> pd.DataFrame:
    """Joined by site and day. Every day that has a forecast must have its air."""
    out = d.drop(columns=[c for c in AIR if c in d]).merge(a, on=KEY, how="left", validate="1:1").sort_values(KEY, ignore_index=True)
    if len(out) != len(d) or out[AIR].isna().any().any():
        raise ContractError("Missing upper-air inputs; no imputation")
    return out


class SiteSteps:
    """Fell and lasted, as in `snowfall2.TwoSteps`, with a small number per site in each step.

    `shape` are extra inputs of the second step. `redraw` teaches on whole weeks drawn again with that seed."""

    def __init__(self, columns: list[str], shape: list[str], proto: Protocol, redraw: int | None = None):
        self.columns, self.shape, self.proto, self.redraw = columns, shape, proto, redraw

    def _second(self, d, row, which):
        return np.column_stack([snowfall2.lasting(d, row, which), (d[self.shape].to_numpy(float)[row] - self.shape_mean) / self.shape_sd])

    def _site(self, d, row=slice(None)):
        at = pd.Index(self.sites).get_indexer(d.site_id.to_numpy()[row])
        if (at < 0).any():
            raise ContractError("A site the model never saw")
        return at

    def fit(self, sources: list[pd.DataFrame], record: pd.DataFrame, winters: set) -> SiteSteps:
        if max(winters) >= 2025:
            raise ContractError("Test winters must not train a model")
        rng = lambda s: np.random.default_rng(s)  # noqa: E731
        self.sites = sorted(set(record.site_id))
        got, start = [], 0
        for d in sources:
            w, row, which = snowfall.days_of(record[record.winter.isin(winters)].reset_index(drop=True), d)
            y = w.fell.to_numpy(float)
            dry = (y == 0) & (np.bincount(which, np.expm1(d.region_mean_log.to_numpy()[row]), len(w)) < snowfall2.DRY_MM)
            use = ~dry | (rng(self.proto["models"]["boosting"]["random_state"]).random(len(w)) < snowfall2.KEEP_DRY)
            weight, day = np.where(dry, 1 / snowfall2.KEEP_DRY, 1.0)[use], use[which]
            if self.redraw is not None:
                week = (pd.to_datetime(w.closed) - pd.Timestamp("2000-01-03")).dt.days.to_numpy() // 7
                weight = weight * rng(self.redraw).poisson(1.0, 3000)[week][use]
            row, which = row[day], (np.cumsum(use) - 1)[which[day]]
            got.append((d, row, which, start, y[use], weight))
            start += int(use.sum())
        shapes = got[0][0][self.shape].to_numpy(float)[got[0][1]]
        self.shape_mean, self.shape_sd = shapes.mean(0), shapes.std(0) + 1e-9
        x = np.concatenate([d[self.columns].to_numpy("float32")[row] for d, row, *_ in got])
        z = np.concatenate([self._second(d, row, which) for d, row, which, *_ in got])
        site = np.concatenate([self._site(d, row) for d, row, *_ in got])
        which = np.concatenate([w + s for _, _, w, s, *_ in got])
        seen, weight = np.concatenate([g[4] for g in got]), np.concatenate([g[5] for g in got])
        self.mean, self.sd = x.mean(0), x.std(0) + 1e-9
        x = self._scaled(x)
        self.b, self.g, self.falls, self.stays = self._curves(x, z, site, which, seen, weight)
        fell, last = expit(x @ self.b[1:] + self.b[0] + self.falls[site]), expit(z @ self.g + self.stays[site])
        xt, hit, per_day = np.column_stack([x, self.falls[site], self.stays[site]]), seen[which] > 0, weight[which]
        rows, y = np.vstack([xt, xt]), np.repeat([1, 0], len(x))
        for _ in range(snowfall2.EM_ROUNDS):  # as in snowfall2: trees learn from how likely it is, given the looks, that snow fell on each day
            q = np.clip(fell * last, 1e-9, 1 - 1e-9)
            stood = np.where(hit, np.minimum(q / np.maximum(snowfall.join(q, which, len(seen))[which], 1e-12), 1), 0)
            given = stood + (1 - stood) * fell * (1 - last) / (1 - q)
            self.trees = HistGradientBoostingClassifier(**{**self.proto["models"]["boosting"], **TREES}, early_stopping=False)
            self.trees.fit(rows, y, sample_weight=np.r_[given * per_day, (1 - given) * per_day] + 1e-9)
            fell = self.trees.predict_proba(xt)[:, 1]
        return self

    def _scaled(self, x):
        return np.clip((x - self.mean) / self.sd, -8, 8).astype(float)

    def _curves(self, x, z, site, which, seen, weight):
        k, q, n, m = x.shape[1], z.shape[1], len(seen), len(self.sites)
        start = np.r_[2.0, np.zeros(q - 1)]

        def loss(v):
            b, g, falls, stays = v[:k + 1], v[k + 1:k + 1 + q], v[k + 1 + q:k + 1 + q + m], v[k + 1 + q + m:]
            fell, last = expit(x @ b[1:] + b[0] + SPREAD * falls[site]), expit(z @ g + SPREAD * stays[site])
            p = np.clip(fell * last, 1e-12, 1 - 1e-9)
            none = np.bincount(which, np.log1p(-p), n)
            some = np.clip(1 - np.exp(none), 1e-12, 1)
            value = -(weight * (seen * np.log(some) + (1 - seen) * none)).sum() + 0.5 * (b[1:] @ b[1:] + (g - start) @ (g - start) + falls @ falls + stays @ stays)
            by = (weight * ((1 - seen) - seen * (1 - some) / some))[which] / (1 - p) * p
            f, s = by * (1 - fell), by * (1 - last)
            return value, np.concatenate([[f.sum()], x.T @ f + b[1:], z.T @ s + g - start, SPREAD * np.bincount(site, f, m) + falls, SPREAD * np.bincount(site, s, m) + stays])

        self.loss = loss if getattr(self, "keep_loss", False) else None  # for the test of its slope
        v = minimize(loss, np.r_[-5, np.zeros(k), start, np.zeros(2 * m)], jac=True, method="L-BFGS-B", options={"maxiter": 400}).x
        return v[:k + 1], v[k + 1:k + 1 + q], SPREAD * v[k + 1 + q:k + 1 + q + m], SPREAD * v[k + 1 + q + m:]

    def fell(self, d: pd.DataFrame) -> np.ndarray:
        x, at = self._scaled(d[self.columns].to_numpy(float)), self._site(d)
        return (expit(x @ self.b[1:] + self.b[0] + self.falls[at]) + self.trees.predict_proba(np.column_stack([x, self.falls[at], self.stays[at]]))[:, 1]) / 2

    def lasted(self, d: pd.DataFrame, row: np.ndarray, which: np.ndarray) -> np.ndarray:
        return expit(self._second(d, row, which) @ self.g + self.stays[self._site(d, row)])

    def stay(self, d: pd.DataFrame) -> np.ndarray:
        """What the place and the season add to the log-odds of lasting, for each row. The rest of it is `snowfall2.lasting` times the first four of `g`."""
        return (d[self.shape].to_numpy(float) - self.shape_mean) / self.shape_sd @ self.g[4:] + self.stays[self._site(d)]


def odds_mean(chances: list[np.ndarray]) -> np.ndarray:
    c = [np.clip(p, 1e-6, 1 - 1e-6) for p in chances]
    return expit(np.mean([np.log(p / (1 - p)) for p in c], axis=0))


def window_days(w: pd.DataFrame, d: pd.DataFrame, model: SiteSteps, name: str) -> pd.DataFrame:
    k, row, which = snowfall.days_of(w, d)
    out = k.loc[which, ["site_id", "winter", "opened", "closed", "fell"]].reset_index(drop=True)
    used, back = np.unique(row, return_inverse=True)
    return out.assign(date=d.date.to_numpy()[row], **{f"{name}_fell": model.fell(d.iloc[used])[back], f"{name}_lasted": model.lasted(d, row, which)})
