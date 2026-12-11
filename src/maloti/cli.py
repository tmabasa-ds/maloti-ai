"""Command line: fetch, dev, attest, freeze, test, status, report, demo, viirs-points, viirs-aggregate, crosswalk."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import pandas as pd

from maloti import __version__, viirs
from maloti.experiment import load_inputs, prepare_all, prepare_leads, run_development, run_stage
from maloti.protocol import bundled_protocol_path
from maloti.providers import openmeteo, tigge
from maloti.report import render_report
from maloti.synthetic import synthetic_data, with_leads
from maloti.util import read_json, write_json
from maloti.vault import (
    LockError,
    VaultError,
    attest,
    hash_inputs,
    make_lock,
    make_spec,
    open_stage,
    read_attestations,
    stage_state,
    verify_lock,
)
from maloti.workspace import Workspace


def cmd_fetch(ws: Workspace, a) -> None:
    proto = ws.protocol()
    provider = a.provider or ("tigge" if "tigge" in proto["forecast"]["provider"] else "open-meteo")
    if provider == "tigge":
        tigge.fetch(proto, ws.abs(a.sites), a.start, a.end, ws.abs(a.output), ws.abs(a.cache), lead_days=a.lead_days, key=os.environ.get("ECMWF_DATASTORES_KEY"))
        return
    openmeteo.fetch(ws.protocol(), ws.abs(a.sites), a.start, a.end, ws.abs(a.output), ws.abs(a.cache), a.pause, a.limit, lead_days=a.lead_days)


def cmd_fetch_tigge(ws: Workspace, a) -> None:
    """Every season in one pass through the ECMWF queue. Exits with code 3 while requests are still queued; rerun to collect them."""
    waiting = tigge.fetch_seasons(ws.protocol(), ws.abs(a.sites), a.years, ws.abs(a.out_dir), ws.abs(a.cache), lead_days=a.lead_days,
                                  key=os.environ.get("ECMWF_DATASTORES_KEY"), max_wait_min=a.max_wait_min)
    if waiting:
        raise SystemExit(3)


def cmd_dev(ws: Workspace, a, synthetic: bool = False) -> dict:
    proto = ws.protocol()
    spec = make_spec(ws, ws.abs(a.sites), [ws.abs(p) for p in a.obs], [ws.abs(p) for p in a.weather])
    sites, obs, weather = load_inputs(ws.abs(spec["sites"]), [ws.abs(p) for p in spec["obs"]], [ws.abs(p) for p in spec["weather"]])
    excluded = sorted({d for f in (getattr(a, "unavailable", None) or []) for d in json.loads(Path(ws.abs(f)).read_text(encoding="utf-8"))})
    if excluded:
        years = {int(d[:4]) for d in excluded}
        if not years <= set(proto.development_years):
            raise ValueError(f"Unavailable forecast days may only be excluded from development seasons, not {sorted(years - set(proto.development_years))}")
        obs = obs[~obs.date.astype(str).str[:10].isin(excluded)].copy()
    rec = run_development(sites, obs, weather, proto, ws.record_dir, synthetic=synthetic, inputs_spec=spec, input_hashes=hash_inputs(ws, spec),
                          excluded_dates=excluded)
    print(f"Development analysis written to {ws.record_dir}")
    print(f"  development events: {rec['power']['events']} (minimum {rec['power']['min_events']}), weather missing: {rec['weather_missing_share']:.2%}")
    cv = rec["blocked_cv"]
    if cv.get("status") == "ok":
        for name, m in cv["models"].items():
            if "skill_vs_reference" in m:
                print(f"  blocked CV {name:18s} skill {m['skill_vs_reference']:+.3f}  95% {m['skill_95pct'][0]:+.3f} to {m['skill_95pct'][1]:+.3f}")
    return rec


def cmd_attest(ws: Workspace, a) -> None:
    attest(ws, a.key, a.value, a.note or "")
    print(f"Recorded: {a.key} = {a.value}")


def cmd_freeze(ws: Workspace, a=None) -> dict:
    proto = ws.protocol()
    dev_path = ws.record_dir / "development.json"
    if not dev_path.exists():
        raise LockError("Run `maloti dev` first.")
    dev = read_json(dev_path)
    lock = make_lock(ws, proto, dev["inputs"], synthetic=dev["synthetic"])
    print(f"Frozen. protocol {lock['protocol_sha256'][:12]}  code {lock['code_sha256'][:12]}  inputs {len(lock['input_sha256'])} files")
    return lock


def cmd_test(ws: Workspace, a) -> dict:
    proto = ws.protocol()
    stage = proto.stage(a.stage)  # unknown stage names fail before anything else
    lock = verify_lock(ws, proto)
    spec = lock["inputs"]
    sites, obs, weather = load_inputs(ws.abs(spec["sites"]), [ws.abs(p) for p in spec["obs"]], [ws.abs(p) for p in spec["weather"]])
    d = prepare_all(sites, obs, weather, proto)
    leads = prepare_leads(sites, obs, weather, proto)

    def runner(status: str) -> dict:
        return run_stage(d, sites, proto, stage, ws.record_dir, synthetic=lock["synthetic"], holdout_status=status, by_lead=leads)

    rec = open_stage(ws, proto, a.stage, runner, reopen_reason=a.reopen)
    m = rec["metrics"][rec["candidate"]]
    print(f"Stage {rec['stage']} ({rec['role']}): train {rec['train_years']} test {rec['test_year']}  holdout: {rec['holdout_status']}")
    print(f"  {rec['candidate']} skill vs {rec['reference']}: {m['skill_vs_reference']:+.3f}  95% {m['skill_95pct'][0]:+.3f} to {m['skill_95pct'][1]:+.3f}")
    print(f"  verdict: {rec['verdict']['status']}. {rec['verdict']['plain']}")
    riv = rec["rival"][f"{rec['candidate']}_vs_{rec['rival']['model']}"]
    print(f"  against persistence (product check): {riv['state']}, Brier difference 95% {riv['delta_brier_95pct'][0]:+.4f} to {riv['delta_brier_95pct'][1]:+.4f}")
    for k, lr in rec["secondary_leads"].items():
        print(f"  lead {k} days (secondary): {lr['verdict']['status'] if lr['status'] == 'ok' else lr['status']}")
    return rec


def cmd_status(ws: Workspace, a=None) -> None:
    proto = ws.protocol()
    print(f"maloti {__version__} | protocol {proto.version} sha256 {proto.sha256[:12]}")
    print(f"development analysis: {'present' if (ws.record_dir / 'development.json').exists() else 'not run'}")
    try:
        lock = verify_lock(ws, proto)
        print(f"lock: valid, frozen {lock['frozen_utc']}{' (synthetic)' if lock['synthetic'] else ''}")
    except LockError as e:
        print(f"lock: {e}")
    att = read_attestations(ws)
    for k in proto["gates"]["required_attestations"]:
        print(f"  attestation {k}: {att.get(k, {}).get('value', 'missing')}")
    for s in proto.stages:
        print(f"stage {s.name} ({s.role}, test {s.test_year}): {stage_state(ws, s.name)}")


def cmd_report(ws: Workspace, a=None) -> Path:
    path = render_report(ws)
    print(f"Research record written to {path}")
    return path


def cmd_demo(ws: Workspace, a) -> Path:
    out = Path(a.out).resolve()
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty. Choose another --out or remove it yourself.")
    demo = Workspace.at(out)
    demo.protocol_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ws.protocol_path if ws.protocol_path.exists() else bundled_protocol_path(), demo.protocol_path)
    sites, obs, weather = synthetic_data()
    data = out / "data"
    data.mkdir(parents=True, exist_ok=True)
    sites.to_csv(data / "sites.csv", index=False)
    obs.to_csv(data / "obs.csv", index=False)
    with_leads(weather, demo.protocol().lead_days_secondary).to_csv(data / "weather.csv", index=False)
    ns = argparse.Namespace(sites=data / "sites.csv", obs=[data / "obs.csv"], weather=[data / "weather.csv"])
    cmd_dev(demo, ns, synthetic=True)
    cmd_freeze(demo)
    for s in demo.protocol().stages:
        cmd_test(demo, argparse.Namespace(stage=s.name, reopen=None))
    return cmd_report(demo)


def cmd_viirs_points(ws: Workspace, a) -> Path:
    proto = ws.protocol()
    pts = viirs.buffer_points(pd.read_csv(ws.abs(a.sites)), proto["satellite"]["buffer_m"])
    out = ws.abs(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pts.to_csv(out, index=False)
    print(f"{len(pts)} points for {pts.Category.nunique()} sites written to {out}. Upload to AppEEARS as a point sample request for the VIIRS snow product.")
    return out


def cmd_viirs_aggregate(ws: Workspace, a) -> Path:
    obs = viirs.aggregate(pd.concat([pd.read_csv(ws.abs(p)) for p in a.appeears], ignore_index=True), ws.protocol(), a.product)
    out = ws.abs(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    obs.to_csv(out, index=False)
    print(f"{len(obs)} site-days written to {out}")
    return out


def cmd_crosswalk(ws: Workspace, a) -> dict:
    proto = ws.protocol()
    modis = pd.concat([pd.read_csv(ws.abs(p)) for p in a.modis], ignore_index=True)
    vi = pd.concat([pd.read_csv(ws.abs(p)) for p in a.viirs], ignore_index=True)
    rec = viirs.crosswalk(modis, vi, proto, {s.name: stage_state(ws, s.name) for s in proto.stages})
    write_json(ws.record_dir / "crosswalk.json", rec)
    for y in rec["years"]:
        print(f"  {y['year']}: {y['status']}" + (f", agreement {y['agreement']:.3f}, event-rate gap {y['event_rate_gap']:.3f}" if "agreement" in y else ""))
    print(f"Handover to {rec['successor']}: {rec['handover']}. {rec['plain']}")
    return rec


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="maloti", description=__doc__)
    p.add_argument("--version", action="version", version=f"maloti {__version__}")
    p.add_argument("--debug", action="store_true", help="show full tracebacks instead of short error messages")
    p.add_argument("--root", default=".", help="project folder holding protocol/, data/ and the run record (default: current folder)")
    p.add_argument("--protocol", default=None)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("fetch", help="retrieve fixed-run forecasts (needs network and confirmed provider terms)")
    a.add_argument("--sites", default="data/maloti_sites.csv")
    a.add_argument("--start", required=True)
    a.add_argument("--end", required=True)
    a.add_argument("--output", required=True)
    a.add_argument("--cache", default="cache")
    a.add_argument("--pause", type=float, default=2.0)
    a.add_argument("--limit", type=int)
    a.add_argument("--lead-days", type=int, default=None, help="forecast lead in days (default: the protocol's primary lead); one output file per lead")
    a.add_argument("--provider", choices=["tigge", "open-meteo"], default=None,
                   help="forecast source (default: the protocol's provider). tigge reads the ECMWF Data Store key from ECMWF_DATASTORES_KEY")
    a = sub.add_parser("fetch-tigge", help="TIGGE control forecasts for several seasons through the ECMWF queue; resumable (exit 3 = still queued)")
    a.add_argument("--sites", default="data/maloti_sites.csv")
    a.add_argument("--years", type=int, nargs="+", required=True)
    a.add_argument("--out-dir", default="weather")
    a.add_argument("--cache", default="cache")
    a.add_argument("--lead-days", type=int, default=None)
    a.add_argument("--max-wait-min", type=float, default=300, help="stop polling after this many minutes; queued work is kept for the next run")
    a = sub.add_parser("dev", help="audit and development-year analysis; never scores a sealed test season")
    a.add_argument("--sites", default="data/maloti_sites.csv")
    a.add_argument("--obs", nargs="+", required=True)
    a.add_argument("--weather", nargs="+", required=True)
    a.add_argument("--unavailable", nargs="*", default=[], help="JSON lists of days ECMWF cannot supply (written by fetch-tigge); excluded and recorded")
    a = sub.add_parser("attest", help="record a provider or data gate as verified by a person")
    a.add_argument("key")
    a.add_argument("value", choices=["yes", "no"])
    a.add_argument("--note", default="")
    sub.add_parser("freeze", help="lock protocol, code and inputs (after dev and attestations)")
    a = sub.add_parser("test", help="open a sealed test stage, once")
    a.add_argument("--stage", required=True)
    a.add_argument("--reopen", default=None, metavar="REASON")
    sub.add_parser("status", help="show lock, attestations and stage states")
    sub.add_parser("report", help="write the static research record (HTML and JSON)")
    a = sub.add_parser("demo", help="run the whole flow on synthetic data in an isolated folder")
    a.add_argument("--out", default="runs/SYNTHETIC_ONLY")
    a = sub.add_parser("viirs-points", help="write the AppEEARS point grid for the VIIRS successor label")
    a.add_argument("--sites", default="data/maloti_sites.csv")
    a.add_argument("--out", default="data/viirs_points.csv")
    a = sub.add_parser("viirs-aggregate", help="turn AppEEARS VIIRS point output into an observation table")
    a.add_argument("--appeears", nargs="+", required=True)
    a.add_argument("--product", required=True, help="product and version as delivered, e.g. VJ110A1.002")
    a.add_argument("--out", required=True)
    a = sub.add_parser("crosswalk", help="check the MODIS to VIIRS handover rule on seasons whose labels may be read")
    a.add_argument("--modis", nargs="+", required=True)
    a.add_argument("--viirs", nargs="+", required=True)
    return p


def explain(e: Exception) -> str:
    """One readable line for the errors a person can fix. Anything else still gets the type name so it can be reported."""
    if isinstance(e, FileNotFoundError):
        where = e.filename or "a required file"
        hint = " Run from the project folder, or pass --root and --protocol." if str(where).endswith("protocol.json") else ""
        return f"File not found: {where}.{hint}"
    if isinstance(e, KeyError):
        return f"A record is missing the field {e}. It may be damaged or from another version."
    return f"{type(e).__name__}: {e}"


def main(argv=None) -> None:
    a = build_parser().parse_args(argv)
    ws = Workspace.at(a.root, a.protocol)
    handlers = {"fetch": cmd_fetch, "fetch-tigge": cmd_fetch_tigge, "dev": cmd_dev,
                "attest": cmd_attest, "freeze": cmd_freeze, "test": cmd_test, "status": cmd_status, "report": cmd_report, "demo": cmd_demo,
                "viirs-points": cmd_viirs_points, "viirs-aggregate": cmd_viirs_aggregate, "crosswalk": cmd_crosswalk}
    try:
        handlers[a.command](ws, a)
    except (LockError, VaultError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        print("Interrupted. Nothing half-written was left behind; `fetch` can be rerun and reuses cached responses.", file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, KeyError) as e:
        if a.debug:
            raise
        print(f"Error: {explain(e)}\n(rerun with --debug for the full traceback)", file=sys.stderr)
        sys.exit(1)


__all__ = ["main", "build_parser"]
