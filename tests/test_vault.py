import argparse
import json

import pytest

from maloti import cli
from maloti.vault import LockError, VaultError, attest, read_ledger, stage_state, verify_lock
from tests.conftest import write_inputs


def ns(ws, s, o, w):
    sp, op, wp = write_inputs(ws, s, o, w)
    return argparse.Namespace(sites=sp, obs=op, weather=wp)


@pytest.fixture
def frozen(ws, data):
    a = ns(ws, *data)
    cli.cmd_dev(ws, a, synthetic=True)
    cli.cmd_freeze(ws)
    return ws, a


def test_freeze_requires_development_run_first(ws):
    with pytest.raises(LockError, match="maloti dev"):
        cli.cmd_freeze(ws)


def test_real_data_cannot_freeze_without_attestations(ws, data):
    cli.cmd_dev(ws, ns(ws, *data), synthetic=False)
    with pytest.raises(LockError, match="attested"):
        cli.cmd_freeze(ws)


def test_attestations_unlock_freeze_when_power_ok(ws, data):
    cli.cmd_dev(ws, ns(ws, *data), synthetic=False)
    for k in ws.protocol()["gates"]["required_attestations"]:
        attest(ws, k, "yes", "test")
    cli.cmd_freeze(ws)
    assert ws.lock_path.exists()


def test_attestation_no_blocks_freeze(ws, data):
    cli.cmd_dev(ws, ns(ws, *data), synthetic=False)
    keys = ws.protocol()["gates"]["required_attestations"]
    for k in keys:
        attest(ws, k, "yes")
    attest(ws, keys[0], "no")
    with pytest.raises(LockError):
        cli.cmd_freeze(ws)


def test_stage_opens_once(frozen):
    ws, _ = frozen
    cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))
    assert stage_state(ws, "primary") == "opened" and stage_state(ws, "model_upgrade") == "sealed"
    with pytest.raises(VaultError, match="already been opened"):
        cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))


def test_reopen_is_flagged(frozen):
    ws, _ = frozen
    cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))
    rec = cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen="plot check"))
    assert rec["holdout_status"] == "reopened_not_a_clean_holdout"
    events = [e["event"] for e in read_ledger(ws)]
    assert events == ["open", "complete", "reopen", "complete"]


def test_errored_stage_may_retry(frozen):
    ws, _ = frozen
    from maloti.vault import open_stage

    def boom(status):
        raise RuntimeError("disk full")

    with pytest.raises(RuntimeError):
        open_stage(ws, ws.protocol(), "primary", boom)
    assert stage_state(ws, "primary") == "errored"
    rec = cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))
    assert rec["holdout_status"] == "opened_after_error_no_prior_result"


@pytest.mark.parametrize("change", ["protocol", "input", "missing_input"])
def test_lock_detects_changes(frozen, change):
    ws, a = frozen
    if change == "protocol":
        r = json.loads(ws.protocol_path.read_text()); r["uncertainty"]["seed"] = 99
        ws.protocol_path.write_text(json.dumps(r))
    elif change == "input":
        with open(a.weather[0], "a") as f:
            f.write("\n")
    else:
        a.obs[0].unlink()
    with pytest.raises(LockError, match="does not match"):
        verify_lock(ws, ws.protocol())
    with pytest.raises(LockError):
        cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))
    assert read_ledger(ws) == []


def test_lock_detects_code_change(frozen, monkeypatch):
    ws, _ = frozen
    monkeypatch.setattr("maloti.vault.code_sha256", lambda: "0" * 64)
    with pytest.raises(LockError, match="code changed"):
        verify_lock(ws, ws.protocol())


def test_unknown_stage_rejected(frozen):
    ws, _ = frozen
    with pytest.raises(Exception, match="Unknown stage"):
        cli.cmd_test(ws, argparse.Namespace(stage="nope", reopen=None))


def test_freeze_rejects_stale_development(ws, data):
    a = ns(ws, *data)
    cli.cmd_dev(ws, a, synthetic=True)
    with open(a.weather[0], "a") as f:
        f.write("\n")
    with pytest.raises(LockError, match="changed"):
        cli.cmd_freeze(ws)
