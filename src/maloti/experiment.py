"""Development analysis and sealed test stages. A stage function never decides whether it is allowed to run: the vault does."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from maloti import __version__
from maloti.audit import audit_tables
from maloti.dataset import prepare, require_weather_coverage
from maloti.evaluation import boot, development_blocked_cv, evaluate, unseen_site
from maloti.models import build_models
from maloti.protocol import Protocol, Stage
from maloti.util import utc_now, write_json
from maloti.verdict import decide

RAW_DEPTH_THRESHOLD_M = 0.01  # deterministic baseline: any forecast snow depth of 1 cm or more


def load_inputs(sites_path, obs_paths, weather_paths):
    sites = pd.read_csv(sites_path)
    obs = pd.concat([pd.read_csv(p) for p in obs_paths], ignore_index=True)
    weather = pd.concat([pd.read_csv(p) for p in weather_paths], ignore_index=True)
    return sites, obs, weather


def run_development(sites, obs, weather, proto: Protocol, out, synthetic: bool = False, inputs_spec: dict | None = None, input_hashes: dict | None = None) -> dict:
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
           "development_years": list(proto.development_years),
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


def run_stage(d: pd.DataFrame, sites: pd.DataFrame, proto: Protocol, stage: Stage, out, synthetic: bool = False, holdout_status: str = "opened_once") -> dict:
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
    models = build_models(proto)
    for name, (cols, model) in models.items():
        model.fit(tr[cols], tr.y)
        te[name] = model.predict_proba(te[cols])[:, 1]
    te["raw_binary"] = (te.depth_end_m >= RAW_DEPTH_THRESHOLD_M).astype(float)
    names = list(models) + ["raw_binary"]
    metrics = {n: evaluate(te.y, te[n]) for n in names}
    ref_brier = metrics[ref]["brier"]
    for n in models:
        if n != ref:
            metrics[n]["skill_vs_reference"] = 1 - metrics[n]["brier"] / ref_brier
            metrics[n].update({k: v for k, v in boot(proto, te, ref, n).items() if k in ("skill_95pct", "delta_brier_95pct")})
    common = te[te.lag2_snow.notna()]
    lag = {n: evaluate(common.y, common[n]) for n in names + ["lag2_snow"]} if common.y.nunique() == 2 else None
    cycle = {}
    for c, g in te.groupby("ifs_cycle"):
        if g.y.nunique() == 2:
            br, bc = evaluate(g.y, g[ref])["brier"], evaluate(g.y, g[cand])["brier"]
            cycle[c] = dict(n=int(len(g)), events=int(g.y.sum()), brier_reference=br, brier_candidate=bc, skill=1 - bc / br)
        else:
            cycle[c] = dict(n=int(len(g)), events=int(g.y.sum()), note="single class; not scored")
    rec = {"schema": "maloti.stage/1", "maloti_version": __version__, "created_utc": utc_now(), "synthetic": synthetic, "stage": stage.name, "role": stage.role,
           "protocol_sha256": proto.sha256, "train_years": list(stage.train_years), "test_year": stage.test_year, "n_train": int(len(tr)), "events_train": int(tr.y.sum()),
           "n_test": int(len(te)), "events_test": int(te.y.sum()), "reference": ref, "candidate": cand, "secondary": cmp["secondary"], "controls": cmp["controls"],
           "holdout_status": holdout_status, "metrics": metrics,
           "contrasts": {"terrain_vs_weather_only": boot(proto, te, "weather_only", cand), "terrain_vs_site_effects": boot(proto, te, "weather_site_effects", cand)},
           "block_sensitivity": [boot(proto, te, ref, cand, block_days=b) for b in proto["uncertainty"]["sensitivity_block_days"]],
           "unseen_site": unseen_site(tr, te, sites, proto), "ifs_cycle_split": cycle, "ifs_cycle_basis": "assumed from run date per provider documentation; verify",
           "lag_subset": lag, "reliability": _reliability(te, [ref, "weather_only", cand])}
    rec["verdict"] = decide(rec, proto["gates"]["min_events"])
    keep = ["site_id", "date", "y", "valid_fraction", "snow_fraction", "lag2_snow", "ifs_cycle"] + names
    te[keep].to_csv(out / f"stage_{stage.name}_predictions.csv", index=False)
    write_json(out / f"stage_{stage.name}.json", rec)
    return rec


def prepare_all(sites, obs, weather, proto: Protocol) -> pd.DataFrame:
    d = prepare(sites, obs, weather, proto)
    require_weather_coverage(d, proto["gates"]["max_weather_missing_share"])
    return d

