import filecmp

import pytest

from maloti import __version__
from maloti.cli import main
from maloti.protocol import bundled_protocol_path
from tests.conftest import PROTOCOL_PATH


def run(args, capsys):
    """Run the CLI and return (exit code, stdout, stderr)."""
    code, extra = 0, ""
    try:
        main(args)
    except SystemExit as e:
        code, extra = (e.code, "") if isinstance(e.code, int) else (1, str(e.code))  # a string code is printed to stderr by Python
    out = capsys.readouterr()
    return code, out.out, out.err + extra


def test_version_flag(capsys):
    code, out, _ = run(["--version"], capsys)
    assert code == 0 and out.strip() == f"maloti {__version__}"


def test_bundled_protocol_matches_the_repository_protocol():
    """One plan, two copies (one ships inside the wheel). They must never drift."""
    assert filecmp.cmp(PROTOCOL_PATH, bundled_protocol_path(), shallow=False)


def test_missing_protocol_gives_a_readable_error_not_a_traceback(tmp_path, capsys):
    code, _, err = run(["--root", str(tmp_path), "status"], capsys)
    assert code == 1 and "File not found" in err and "--root" in err and "Traceback" not in err


def test_debug_flag_shows_the_real_exception(tmp_path):
    with pytest.raises(FileNotFoundError):
        main(["--debug", "--root", str(tmp_path), "status"])


def test_status_on_a_fresh_workspace(ws, capsys):
    code, out, _ = run(["--root", str(ws.root), "status"], capsys)
    assert code == 0 and "development analysis: not run" in out and "stage primary" in out and "sealed" in out
    assert "attestation licence_confirmed: missing" in out


def test_attest_is_recorded_and_bad_values_are_refused(ws, capsys):
    code, out, _ = run(["--root", str(ws.root), "attest", "licence_confirmed", "yes", "--note", "checked terms"], capsys)
    assert code == 0 and "licence_confirmed = yes" in out
    _, out, _ = run(["--root", str(ws.root), "status"], capsys)
    assert "attestation licence_confirmed: yes" in out
    code, _, err = run(["--root", str(ws.root), "attest", "licence_confirmed", "maybe"], capsys)
    assert code == 2 and "invalid choice" in err


def test_freeze_and_test_stop_cleanly_before_their_preconditions(ws, capsys):
    code, _, err = run(["--root", str(ws.root), "freeze"], capsys)
    assert code == 2 and err.startswith("Stopped:") and "maloti dev" in err
    code, _, err = run(["--root", str(ws.root), "test", "--stage", "primary"], capsys)
    assert code == 2 and "No protocol.lock.json" in err


def test_unknown_stage_is_a_clean_error(ws, capsys):
    code, _, err = run(["--root", str(ws.root), "test", "--stage", "nope"], capsys)
    assert code == 1 and "Unknown stage" in err


def test_fetch_with_missing_sites_file_is_readable(ws, capsys):
    code, _, err = run(["--root", str(ws.root), "fetch", "--start", "2024-06-01", "--end", "2024-06-02", "--output", "data/w.csv"], capsys)
    assert code == 1 and "File not found" in err and "Traceback" not in err


def test_demo_runs_from_a_folder_without_a_protocol_and_refuses_to_overwrite(tmp_path, capsys):
    out_dir = tmp_path / "demo"
    code, out, _ = run(["--root", str(tmp_path), "demo", "--out", str(out_dir)], capsys)
    report = out_dir / "runs" / "record" / "report.html"
    assert code == 0 and report.exists() and "Synthetic" in report.read_text(encoding="utf-8")
    assert "Research record written" in out
    code, _, err = run(["--root", str(tmp_path), "demo", "--out", str(out_dir)], capsys)
    assert code != 0 and "not empty" in str(err)
