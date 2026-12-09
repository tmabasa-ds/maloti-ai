"""Command line: fetch, dev, attest, freeze, test, status, report, demo."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from maloti import __version__
from maloti.experiment import load_inputs, prepare_all, run_development, run_stage
from maloti.protocol import bundled_protocol_path
from maloti.providers import openmeteo
from maloti.report import render_report
from maloti.synthetic import synthetic_data
from maloti.util import read_json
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
    openmeteo.fetch(ws.protocol(), ws.abs(a.sites), a.start, a.end, ws.abs(a.output), ws.abs(a.cache), a.pause, a.limit)


def cmd_dev(ws: Workspace, a, synthetic: bool = False) -> dict:
    proto = ws.protocol()
    spec = make_spec(ws, ws.abs(a.sites), [ws.abs(p) for p in a.obs], [ws.abs(p) for p in a.weather])
    sites, obs, weather = load_inputs(ws.abs(spec["sites"]), [ws.abs(p) for p in spec["obs"]], [ws.abs(p) for p in spec["weather"]])
    rec = run_development(sites, obs, weather, proto, ws.record_dir, synthetic=synthetic, inputs_spec=spec, input_hashes=hash_inputs(ws, spec))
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

    def runner(status: str) -> dict:
        return run_stage(d, sites, proto, stage, ws.record_dir, synthetic=lock["synthetic"], holdout_status=status)

    rec = open_stage(ws, proto, a.stage, runner, reopen_reason=a.reopen)
    m = rec["metrics"][rec["candidate"]]
    print(f"Stage {rec['stage']} ({rec['role']}): train {rec['train_years']} test {rec['test_year']}  holdout: {rec['holdout_status']}")
    print(f"  {rec['candidate']} skill vs {rec['reference']}: {m['skill_vs_reference']:+.3f}  95% {m['skill_95pct'][0]:+.3f} to {m['skill_95pct'][1]:+.3f}")
    print(f"  verdict: {rec['verdict']['status']}. {rec['verdict']['plain']}")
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
    weather.to_csv(data / "weather.csv", index=False)
    ns = argparse.Namespace(sites=data / "sites.csv", obs=[data / "obs.csv"], weather=[data / "weather.csv"])
    cmd_dev(demo, ns, synthetic=True)
    cmd_freeze(demo)
    for s in demo.protocol().stages:
        cmd_test(demo, argparse.Namespace(stage=s.name, reopen=None))
    return cmd_report(demo)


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
    a = sub.add_parser("dev", help="audit and development-year analysis; never scores a sealed test season")
    a.add_argument("--sites", default="data/maloti_sites.csv")
    a.add_argument("--obs", nargs="+", required=True)
    a.add_argument("--weather", nargs="+", required=True)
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
    handlers = {"fetch": cmd_fetch, "dev": cmd_dev, "attest": cmd_attest, "freeze": cmd_freeze, "test": cmd_test, "status": cmd_status, "report": cmd_report, "demo": cmd_demo}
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
