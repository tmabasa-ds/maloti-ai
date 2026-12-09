"""Scoring, uncertainty and the two unseen-site designs."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

from maloti.models import build_models
from maloti.protocol import Protocol

SPATIAL_MODELS = ("raw_calibrated", "weather_only", "terrain_logistic", "terrain_boosting")


def evaluate(y, p) -> dict:
    p = np.clip(p, 0, 1)
    y = np.asarray(y, dtype=int)
    if len(np.unique(y)) != 2:
        raise ValueError("Evaluation split has only one class")
    return {"n": int(len(y)), "events": int(y.sum()), "prevalence": float(y.mean()), "brier": float(brier_score_loss(y, p)),
            "log_loss": float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1])), "average_precision": float(average_precision_score(y, p)),
            "roc_auc": float(roc_auc_score(y, p))}


def bootstrap_paired(frame: pd.DataFrame, ref: str, model: str, n: int, block_days: int, seed: int) -> dict:
    """Resample whole time blocks (all sites together). Positive delta or skill favours `model` over `ref`.
    Exploratory: a handful of storms per season limits what any interval can mean."""
    z = frame.copy()
    z["block"] = (z.date - z.date.min()).dt.days // block_days
    z["e_ref"] = (z[ref] - z.y) ** 2
    z["e_mod"] = (z[model] - z.y) ** 2
    g = z.groupby("block")
    b = g[["e_ref", "e_mod"]].sum().join(g.size().rename("n")).to_numpy()
    rng = np.random.default_rng(seed)
    draws = rng.integers(len(b), size=(n, len(b)))
    v = b[draws].sum(axis=1)
    delta = (v[:, 0] - v[:, 1]) / v[:, 2]
    skill = 1 - v[:, 1] / v[:, 0]

    def q(x):
        return [float(a) for a in np.quantile(x, [0.025, 0.975])]

    return {"block_days": block_days, "n_blocks": int(len(b)), "delta_brier_95pct": q(delta), "skill_95pct": q(skill)}


def boot(proto: Protocol, frame, ref, model, block_days=None) -> dict:
    u = proto["uncertainty"]
    return bootstrap_paired(frame, ref, model, u["bootstrap_draws"], block_days or u["block_days"], u["seed"])


def km_between(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * 6371.0088 * np.arcsin(np.sqrt(a))


def sites_within_km(site_id: str, sites: pd.DataFrame, km: float) -> set:
    s = sites.set_index("site_id")
    ref = s.loc[site_id]
    dist = km_between(ref.latitude, ref.longitude, s.latitude.to_numpy(), s.longitude.to_numpy())
    return set(s.index[dist <= km])


def _summarise_oof(oof: pd.DataFrame, proto: Protocol, ref: str, names=SPATIAL_MODELS) -> dict:
    cand = proto["comparison"]["candidate"]
    if oof.y.nunique() != 2:
        return {"status": "single_class"}
    base = evaluate(oof.y, oof[ref])["brier"]
    models = {}
    for name in names:
        e = evaluate(oof.y, oof[name])
        if name != ref:
            e["skill_vs_reference"] = 1 - e["brier"] / base
            e["skill_95pct"] = boot(proto, oof, ref, name)["skill_95pct"]
        models[name] = e
    pairs = {"terrain_vs_weather_only": boot(proto, oof, "weather_only", cand)} if cand in oof and "weather_only" in oof else {}
    return {"status": "ok", "n": int(len(oof)), "events": int(oof.y.sum()), "held_out_sites": int(oof.site_id.nunique()), "reference": ref, "models": models, "pairs": pairs}


def unseen_site(train: pd.DataFrame, test: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> dict:
    """Train on other sites in the training seasons (excluding neighbours within the buffer), score the held-out site in the test season."""
    km = proto["spatial"]["buffer_km"]
    ref = proto["comparison"]["reference"]
    parts, skipped = [], 0
    for sid in sorted(test.site_id.unique()):
        te = test[test.site_id == sid]
        tr = train[~train.site_id.isin(sites_within_km(sid, sites, km))]
        if tr.y.nunique() < 2:
            skipped += 1
            continue
        part = te[["site_id", "date", "y"]].copy()
        for name, (cols, model) in build_models(proto).items():
            if name in SPATIAL_MODELS:
                model.fit(tr[cols], tr.y)
                part[name] = model.predict_proba(te[cols])[:, 1]
        parts.append(part)
    if not parts:
        return {"status": "no_folds", "folds_skipped": skipped, "buffer_km": km}
    out = _summarise_oof(pd.concat(parts, ignore_index=True), proto, ref)
    out.update(folds_skipped=skipped, buffer_km=km)
    return out


def development_blocked_cv(dev: pd.DataFrame, sites: pd.DataFrame, proto: Protocol) -> dict:
    """Development years only. Hold out one site (and neighbours within the buffer) in one year-month block, and train on
    other sites in other blocks with a gap in days around the held-out block. Pessimistic by design."""
    km, gap = proto["spatial"]["buffer_km"], proto["spatial"]["gap_days"]
    ref = proto["comparison"]["reference"]
    dev = dev.copy()
    dev["block"] = dev.date.dt.year * 100 + dev.date.dt.month
    parts, skipped = [], 0
    for blk in sorted(dev.block.unique()):
        inblk = dev[dev.block == blk]
        lo, hi = inblk.date.min() - pd.Timedelta(days=gap), inblk.date.max() + pd.Timedelta(days=gap)
        pool = dev[(dev.date < lo) | (dev.date > hi)]
        for sid in sorted(inblk.site_id.unique()):
            te = inblk[inblk.site_id == sid]
            tr = pool[~pool.site_id.isin(sites_within_km(sid, sites, km))]
            if tr.y.nunique() < 2:
                skipped += 1
                continue
            part = te[["site_id", "date", "y"]].copy()
            for name, (cols, model) in build_models(proto).items():
                if name in SPATIAL_MODELS:
                    model.fit(tr[cols], tr.y)
                    part[name] = model.predict_proba(te[cols])[:, 1]
            parts.append(part)
    if not parts:
        return {"status": "no_folds", "folds_skipped": skipped, "buffer_km": km, "gap_days": gap}
    out = _summarise_oof(pd.concat(parts, ignore_index=True), proto, ref)
    out.update(folds_skipped=skipped, buffer_km=km, gap_days=gap)
    return out
