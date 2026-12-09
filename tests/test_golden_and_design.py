"""Numerical equivalence with the verified v0.1.1 pipeline, plus design checks that the evaluation cannot be fooled by site identity."""
import argparse
import json
from pathlib import Path

import pytest

from maloti import cli
from maloti.experiment import prepare_all, run_stage
from maloti.synthetic import make_world
from maloti.util import read_json
from tests.conftest import write_inputs

GOLDEN = json.loads((Path(__file__).parent / "golden" / "v011_synthetic_metrics.json").read_text())
KEYS = ["n", "events", "brier", "log_loss", "average_precision", "roc_auc"]


@pytest.fixture(scope="module")
def stages(tmp_path_factory, proto):
    from maloti.synthetic import synthetic_data
    s, o, w = synthetic_data()
    d = prepare_all(s, o, w, proto)
    out = tmp_path_factory.mktemp("stages")
    return {st.name: run_stage(d, s, proto, st, out, synthetic=True) for st in proto.stages}


@pytest.mark.parametrize("stage,old", [("primary", "validation"), ("model_upgrade", "test")])
def test_matches_v011_metrics(stages, stage, old):
    new = stages[stage]["metrics"]
    for model, vals in GOLDEN[old].items():
        for k in KEYS:
            if k in vals:
                assert new[model][k] == pytest.approx(vals[k], abs=1e-9), (stage, model, k)


def test_stage_record_is_complete(stages):
    r = stages["primary"]
    for k in ("metrics", "contrasts", "block_sensitivity", "unseen_site", "ifs_cycle_split", "reliability", "verdict", "holdout_status"):
        assert k in r
    assert r["verdict"]["status"] in {"supported", "not_supported", "inconclusive", "underpowered"}


def run_world(tmp_path, proto_path, **world):
    import shutil

    from maloti.workspace import Workspace
    ws = Workspace.at(tmp_path)
    ws.protocol_path.parent.mkdir(parents=True)
    shutil.copyfile(proto_path, ws.protocol_path)
    sp, op, wp = write_inputs(ws, *make_world(**world))
    a = argparse.Namespace(sites=sp, obs=op, weather=wp)
    cli.cmd_dev(ws, a, synthetic=True)
    cli.cmd_freeze(ws)
    cli.cmd_test(ws, argparse.Namespace(stage="primary", reopen=None))
    return read_json(ws.record_dir / "stage_primary.json")


def test_site_identity_alone_is_not_declared_supported(tmp_path):
    """Truth has random site offsets and no terrain effect at all. The terrain model must not be judged supported."""
    root = Path(__file__).resolve().parents[1] / "protocol" / "protocol.json"
    for i, seed in enumerate((1, 2)):
        rec = run_world(tmp_path / f"w{i}", root, seed=seed, terrain_effect=0.0, site_effect_sd=1.0)
        assert rec["verdict"]["status"] != "supported", (seed, rec["verdict"])


def test_a_real_terrain_effect_is_detected(tmp_path):
    """Positive control: when elevation and aspect really drive snow, all three checks pass at unseen sites too."""
    root = Path(__file__).resolve().parents[1] / "protocol" / "protocol.json"
    rec = run_world(tmp_path, root, seed=1, terrain_effect=3.0, site_effect_sd=0.0)
    assert rec["verdict"]["status"] == "supported"
