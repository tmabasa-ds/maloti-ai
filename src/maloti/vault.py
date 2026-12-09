"""Protocol lock and test-season vault.

The lock ties together the protocol, the analysis code and the exact input files. A sealed test stage can only run against a valid lock,
and only once. Reopening is possible but is recorded and marks the result as no longer a clean holdout. This is a discipline tool with an
audit trail, not security: anyone with the files can still open them by hand, and the ledger is how that would show.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Callable
from pathlib import Path

from maloti import __version__
from maloti.protocol import Protocol
from maloti.util import read_json, sha256_file, utc_now, write_json
from maloti.workspace import Workspace


class LockError(RuntimeError):
    pass


class VaultError(RuntimeError):
    pass


def code_sha256() -> str:
    """Hash of every Python source file in the package, by relative name and content."""
    pkg = Path(__file__).parent
    h = hashlib.sha256()
    for f in sorted(pkg.rglob("*.py")):
        h.update(f.relative_to(pkg).as_posix().encode())
        h.update(f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def hash_inputs(ws: Workspace, spec: dict) -> dict:
    paths = [spec["sites"], *spec["obs"], *spec["weather"]]
    return {p: sha256_file(ws.abs(p)) for p in paths}


def make_spec(ws: Workspace, sites, obs, weather) -> dict:
    return {"sites": ws.rel(sites), "obs": [ws.rel(p) for p in obs], "weather": [ws.rel(p) for p in weather]}


def read_attestations(ws: Workspace) -> dict:
    return read_json(ws.attestations_path) if ws.attestations_path.exists() else {}


def attest(ws: Workspace, key: str, value: str, note: str = "") -> dict:
    if value not in ("yes", "no"):
        raise ValueError("Attestation value must be 'yes' or 'no'")
    data = read_attestations(ws)
    data[key] = {"value": value, "note": note, "utc": utc_now()}
    write_json(ws.attestations_path, data)
    return data


def _git_commit(root: Path) -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5, check=False)
        return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def make_lock(ws: Workspace, proto: Protocol, spec: dict, synthetic: bool = False) -> dict:
    dev_path = ws.record_dir / "development.json"
    if not dev_path.exists():
        raise LockError("Run the development analysis first: freezing before reading the audit defeats the purpose.")
    dev = read_json(dev_path)
    hashes = hash_inputs(ws, spec)
    if dev["protocol_sha256"] != proto.sha256:
        raise LockError("The development analysis was run under a different protocol. Rerun it.")
    if dev["input_sha256"] != hashes:
        raise LockError("Input files changed since the development analysis. Rerun it.")
    att = read_attestations(ws)
    missing = [k for k in proto["gates"]["required_attestations"] if att.get(k, {}).get("value") != "yes"]
    if missing and not synthetic:
        raise LockError(f"Provider and data gates not attested as 'yes': {missing}. Verify each in the smoke test, then run: maloti attest KEY yes --note ...")
    if not dev["power"]["ok"] and not synthetic:
        raise LockError(f"Development years hold {dev['power']['events']} events; the protocol minimum is {dev['power']['min_events']}.")
    lock = {"schema": "maloti.lock/1", "frozen_utc": utc_now(), "maloti_version": __version__, "synthetic": synthetic, "protocol_version": proto.version,
            "protocol_sha256": proto.sha256, "code_sha256": code_sha256(), "inputs": spec, "input_sha256": hashes, "attestations": att, "git_commit": _git_commit(ws.root)}
    write_json(ws.lock_path, lock)
    return lock


def verify_lock(ws: Workspace, proto: Protocol) -> dict:
    if not ws.lock_path.exists():
        raise LockError("No protocol.lock.json. Run: maloti freeze ...")
    lock = read_json(ws.lock_path)
    problems = []
    if lock["protocol_sha256"] != proto.sha256:
        problems.append("protocol file changed since freezing")
    if lock["code_sha256"] != code_sha256():
        problems.append("analysis code changed since freezing")
    for path, digest in lock["input_sha256"].items():
        f = ws.abs(path)
        if not f.exists():
            problems.append(f"input missing: {path}")
        elif sha256_file(f) != digest:
            problems.append(f"input changed: {path}")
    if problems:
        raise LockError("Lock does not match the current state: " + "; ".join(problems) + ". Re-freezing is a deliberate act: it must happen before any test season is opened.")
    return lock


def read_ledger(ws: Workspace) -> list[dict]:
    if not ws.ledger_path.exists():
        return []
    return [json.loads(line) for line in ws.ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _append(ws: Workspace, entry: dict) -> None:
    ws.ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with open(ws.ledger_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def stage_state(ws: Workspace, stage: str) -> str:
    """sealed | opened | errored. A stage that errored before ever completing produced no result, so it may be retried."""
    state, completed = "sealed", False
    for e in read_ledger(ws):
        if e["stage"] != stage:
            continue
        if e["event"] in ("open", "reopen"):
            state = "opened"
        elif e["event"] == "complete":
            state, completed = "opened", True
        elif e["event"] == "error":
            state = "opened" if completed else "errored"
    return state


def open_stage(ws: Workspace, proto: Protocol, stage_name: str, runner: Callable[[str], dict], reopen_reason: str | None = None) -> dict:
    proto.stage(stage_name)  # raises for unknown names
    lock = verify_lock(ws, proto)
    state = stage_state(ws, stage_name)
    if state == "opened":
        if not reopen_reason:
            raise VaultError(f"Stage {stage_name!r} has already been opened. A clean holdout can be read once. To look again, pass --reopen 'reason'; "
                             f"the result will be marked as no longer a clean holdout.")
        status, event = "reopened_not_a_clean_holdout", "reopen"
    elif state == "errored":
        status, event = "opened_after_error_no_prior_result", "open"
    else:
        status, event = "opened_once", "open"
    _append(ws, {"event": event, "stage": stage_name, "utc": utc_now(), "lock_protocol_sha256": lock["protocol_sha256"], "lock_code_sha256": lock["code_sha256"],
                 "reason": reopen_reason})
    try:
        rec = runner(status)
    except Exception as exc:
        _append(ws, {"event": "error", "stage": stage_name, "utc": utc_now(), "error": f"{type(exc).__name__}: {exc}"})
        raise
    _append(ws, {"event": "complete", "stage": stage_name, "utc": utc_now()})
    return rec
