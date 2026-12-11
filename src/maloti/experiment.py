"""Development analysis and sealed test stages. A stage function never decides whether it is allowed to run: the vault does."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from maloti import __version__
from maloti.audit import audit_tables, storm_visibility
from maloti.dataset import prepare, require_weather_coverage
from maloti.evaluation import boot, development_blocked_cv, evaluate, unseen_site
from maloti.models import build_models
from maloti.protocol import Protocol, Stage
from maloti.schemas import sensitivity_column
from maloti.util import utc_now, write_json
from maloti.verdict import decide, interval_state

RAW_DEPTH_THRESHOLD_M = 0.01  # deterministic baseline: any forecast snow depth of 1 cm or more


def load_inputs(sites_path, obs_paths, weather_paths):
    sites = pd.read_csv(sites_path)
    obs = pd.concat([pd.read_csv(p) for p in obs_paths], ignore_index=True)
    weather = pd.concat([pd.read_csv(p) for p in weather_paths], ignore_index=True)
    return sites, obs, weather


def run_development(sites, obs, weather, proto: Protocol, out, synthetic: bool = False, inputs_spec: dict | None = None, input_hashes: dict | None = None,
                    excluded_dates: list[str] | None = None) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d = prepare(sites, obs, weather, proto)
    missing_share = require_weather_coverage(d, proto["gates"]["max_weather_missing_share"])
    tables = audit_tables(d, sites, proto)
    files = []
    for name, table in tables.items():
        fname = "coverage.csv" if name == "coverage" else f"audit_{name}.csv"
        table.to_csv(out / fname, index=False)
        files.append(fname)
    dev = d[d.eligible & d.year.isin(proto.development_years)].copy()
    dev["y"] = dev.y.astype(int)
    events = {int(y): int(g.y.sum()) for y, g in dev.groupby("year")}
    min_events = proto["gates"]["min_events"]
    rec = {"schema": "maloti.development/1", "maloti_version": __version__, "created_utc": utc_now(), "synthetic": synthetic, "protocol_sha256": proto.sha256,
           "protocol_version": proto.version, "inputs": inputs_spec or {}, "input_sha256": input_hashes or {}, "weather_missing_share": missing_share,
           "development_years": list(proto.development_years), "excluded_unavailable_forecast_dates": list(excluded_dates or []),
           "development_rows": int(len(dev)), "development_events_by_year": events, "power": {"min_events": min_events, "events": int(sum(events.values())),
           "ok": sum(events.values()) >= min_events}, "audit_files": files,
           "blocked_cv": development_blocked_cv(dev, sites, proto) if dev.y.nunique() == 2 else {"status": "single_class"}}
    write_json(out / "development.json", rec)
    return rec


def _reliability(te: pd.DataFrame, names) -> list[dict]:
    rows = []
    for name in names:
        p = te[name]
        for j in range(10):
            mask = (p >= j / 10) & ((p < (j + 1) / 10) if j < 9 else (p <= 1))
            sub = te[mask]
            if len(sub):
                rows.append(dict(model=name, bin=j, n=int(len(sub)), mean_p=float(sub[name].mean()), event_rate=float(sub.y.mean())))
    return rows


def _fit_predict(tr: pd.DataFrame, te: pd.DataFrame, proto: Protocol) -> tuple[pd.DataFrame, list[str]]:
    te = te.copy()
    models = build_models(proto)
    for name, (cols, model) in models.items():
        model.fit(tr[cols], tr.y)
        te[name] = model.predict_proba(te[cols])[:, 1]
    te["raw_binary"] = (te.depth_end_m >= RAW_DEPTH_THRESHOLD_M).astype(float)
    return te, list(models) + ["raw_binary"]


def _metrics(te: pd.DataFrame, proto: Protocol, names: list[str]) -> dict:
    ref = proto["comparison"]["reference"]
    metrics = {n: evaluate(te.y, te[n]) for n in names}
    ref_brier = metrics[ref]["brier"]
    for n in names:
        if n not in (ref, "raw_binary"):
            metrics[n]["skill_vs_reference"] = 1 - metrics[n]["brier"] / ref_brier
            metrics[n].update({k: v for k, v in boot(proto, te, ref, n).items() if k in ("skill_95pct", "delta_brier_95pct")})
    return metrics


def _rival(te: pd.DataFrame, proto: Protocol) -> dict:
    """Pre-registered product check against persistence. Positive Brier difference favours the model over persistence."""
    rival, cand = proto["comparison"]["rival"], proto["comparison"]["candidate"]
    out = {"model": rival, "image_lag_days": proto.image_lag_days(int(te.lead_days.iloc[0])), "max_age_days": proto["persistence"]["max_age_days"]}
    for name in (cand, "terrain_persistence"):
        b = boot(proto, te, rival, name)
        out[f"{name}_vs_{rival}"] = {**b, "state": interval_state(*b["delta_brier_95pct"])}
    return out


def _label_sensitivity(elig: pd.DataFrame, stage: Stage, proto: Protocol) -> list[dict]:
    """Refit the reference and candidate on the label made at each alternative NDSI threshold, and score the same test season."""
    ref, cand = proto["comparison"]["reference"], proto["comparison"]["candidate"]
    rows = []
    for t in proto["endpoint"].get("ndsi_sensitivity", []):
        col = "y_" + sensitivity_column(t).removeprefix("snow_pixel_share_")
        if col not in elig.columns:
            rows.append({"ndsi_threshold": t, "status": "not_exported"})
            continue
        z = elig[elig[col].notna()].copy()
        z["y"] = z[col].astype(int)
        tr, te = z[z.year.isin(stage.train_years)], z[z.year == stage.test_year].copy()
        if tr.y.nunique() != 2 or te.y.nunique() != 2:
            rows.append({"ndsi_threshold": t, "status": "single_class"})
            continue
        models = build_models(proto)
        for name in (ref, cand):
            cols, model = models[name]
            model.fit(tr[cols], tr.y)
            te[name] = model.predict_proba(te[cols])[:, 1]
        b = boot(proto, te, ref, cand)
        rows.append({"ndsi_threshold": t, "status": "ok", "n_test": int(len(te)), "events_test": int(te.y.sum()), "skill_95pct": b["skill_95pct"],
                     "state": interval_state(*b["skill_95pct"])})
    return rows


def _lead_record(d: pd.DataFrame, sites: pd.DataFrame, proto: Protocol, stage: Stage, lead: int) -> dict:
    """Secondary endpoint: the same models, checks and verdict at a longer lead time. Reported separately, never pooled with the primary."""
    missing = float(d.weather_missing.mean())
    limit = proto["gates"]["max_weather_missing_share"]
    if missing > limit:
        return {"lead_days": lead, "status": "weather_missing", "weather_missing_share": missing}
    cmp = proto["comparison"]
    ref, cand = cmp["reference"], cmp["candidate"]
    elig = d[d.eligible].copy()
    elig["y"] = elig.y.astype(int)
    tr, te = elig[elig.year.isin(stage.train_years)], elig[elig.year == stage.test_year]
    if tr.y.nunique() != 2 or te.y.nunique() != 2:
        return {"lead_days": lead, "status": "single_class"}
    te, names = _fit_predict(tr, te, proto)
    metrics = _metrics(te, proto, [n for n in names if n != "raw_binary"])
    rec = {"lead_days": lead, "status": "ok", "role": "secondary", "n_train": int(len(tr)), "events_train": int(tr.y.sum()), "n_test": int(len(te)),
           "events_test": int(te.y.sum()), "reference": ref, "candidate": cand, "weather_missing_share": missing,
           "metrics": {n: metrics[n] for n in (ref, cand, "weather_only", cmp["rival"], "terrain_persistence")},
           "contrasts": {"terrain_vs_weather_only": boot(proto, te, "weather_only", cand), "terrain_vs_site_effects": boot(proto, te, "weather_site_effects", cand)},
           "unseen_site": unseen_site(tr, te, sites, proto), "rival": _rival(te, proto)}
    rec["verdict"] = decide(rec, proto["gates"]["min_events"])
    return rec


def run_stage(d: pd.DataFrame, sites: pd.DataFrame, proto: Protocol, stage: Stage, out, synthetic: bool = False, holdout_status: str = "opened_once",
              by_lead: dict[int, pd.DataFrame] | None = None) -> dict:
    """Score one sealed stage. `d` is the primary-lead table; `by_lead` holds tables for secondary leads that have forecasts.
    Opening a stage scores every lead at once, so a secondary lead can never be peeked at separately."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cmp = proto["comparison"]
    ref, cand = cmp["reference"], cmp["candidate"]
    elig = d[d.eligible].copy()
    elig["y"] = elig.y.astype(int)
    tr = elig[elig.year.isin(stage.train_years)]
    te = elig[elig.year == stage.test_year].copy()
    if tr.y.nunique() != 2 or te.y.nunique() != 2:
        raise ValueError(f"Stage {stage.name}: both classes are needed in training and test data; see development audit")
    te, names = _fit_predict(tr, te, proto)
    metrics = _metrics(te, proto, names)
    common = te[te.lag2_snow.notna()]
    lag = {n: evaluate(common.y, common[n]) for n in names + ["lag2_snow"]} if common.y.nunique() == 2 else None
    cycle = {}
    for c, g in te.groupby("ifs_cycle"):
        if g.y.nunique() == 2:
            br, bc = evaluate(g.y, g[ref])["brier"], evaluate(g.y, g[cand])["brier"]
            cycle[c] = dict(n=int(len(g)), events=int(g.y.sum()), brier_reference=br, brier_candidate=bc, skill=1 - bc / br)
        else:
            cycle[c] = dict(n=int(len(g)), events=int(g.y.sum()), note="single class; not scored")
    vis = storm_visibility(d[d.year == stage.test_year], proto).to_dict(orient="records")
    leads = {}
    for k in proto.lead_days_secondary:
        dk = (by_lead or {}).get(k)
        leads[str(k)] = {"lead_days": k, "status": "no_forecasts"} if dk is None else _lead_record(dk, sites, proto, stage, k)
    rec = {"schema": "maloti.stage/1", "maloti_version": __version__, "created_utc": utc_now(), "synthetic": synthetic, "stage": stage.name, "role": stage.role,
           "protocol_sha256": proto.sha256, "train_years": list(stage.train_years), "test_year": stage.test_year, "n_train": int(len(tr)), "events_train": int(tr.y.sum()),
           "n_test": int(len(te)), "events_test": int(te.y.sum()), "reference": ref, "candidate": cand, "secondary": cmp["secondary"], "controls": cmp["controls"],
           "holdout_status": holdout_status, "lead_days": proto.lead_days_primary, "metrics": metrics,
           "contrasts": {"terrain_vs_weather_only": boot(proto, te, "weather_only", cand), "terrain_vs_site_effects": boot(proto, te, "weather_site_effects", cand)},
           "block_sensitivity": [boot(proto, te, ref, cand, block_days=b) for b in proto["uncertainty"]["sensitivity_block_days"]],
           "unseen_site": unseen_site(tr, te, sites, proto), "ifs_cycle_split": cycle, "ifs_cycle_basis": "assumed from run date per provider documentation; verify",
           "lag_subset": lag, "reliability": _reliability(te, [ref, "weather_only", cand]), "rival": _rival(te, proto),
           "label_sensitivity": _label_sensitivity(elig, stage, proto), "storm_visibility": vis, "secondary_leads": leads}
    rec["verdict"] = decide(rec, proto["gates"]["min_events"])
    keep = ["site_id", "date", "y", "valid_fraction", "snow_fraction", "lag2_snow", "persist_snow", "persist_age_days", "ifs_cycle"] + names
    te[keep].to_csv(out / f"stage_{stage.name}_predictions.csv", index=False)
    write_json(out / f"stage_{stage.name}.json", rec)
    return rec


def prepare_leads(sites, obs, weather, proto: Protocol) -> dict[int, pd.DataFrame]:
    """Analysis tables for the secondary leads that have forecasts in the input files."""
    have = set(weather["lead_days"].astype(int)) if "lead_days" in weather.columns else {1}
    return {k: prepare(sites, obs, weather, proto, lead_days=k) for k in proto.lead_days_secondary if k in have}


def prepare_all(sites, obs, weather, proto: Protocol) -> pd.DataFrame:
    d = prepare(sites, obs, weather, proto)
    require_weather_coverage(d, proto["gates"]["max_weather_missing_share"])
    return d

