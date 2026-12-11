import copy
import json

import pytest

from maloti.protocol import Protocol, ProtocolError, validate


def raw(proto):
    return copy.deepcopy(proto.raw)


def test_hash_is_stable_and_sensitive(proto):
    assert proto.sha256 == Protocol(raw(proto)).sha256
    r = raw(proto); r["uncertainty"]["seed"] = 7
    assert Protocol(r).sha256 != proto.sha256


def test_hash_ignores_key_order(proto):
    r = json.loads(json.dumps(proto.raw)); r = dict(reversed(list(r.items())))
    assert Protocol(r).sha256 == proto.sha256


def test_stages_and_primary(proto):
    assert [s.name for s in proto.stages] == ["primary", "model_upgrade"]
    assert proto.primary_stage.test_year == 2025 and proto.primary_stage.train_years == tuple(range(2016, 2025))
    with pytest.raises(ProtocolError):
        proto.stage("nope")


@pytest.mark.parametrize("edit,match", [
    (lambda r: r["splits"]["stages"][0].update(test_year=2024, train_years=[]), "development year"),
    (lambda r: r["splits"]["stages"][0].update(train_years=[2024, 2025]), "also a training year"),
    (lambda r: r["splits"]["stages"][1].update(role="primary"), "Exactly one"),
    (lambda r: r["splits"]["stages"][1].update(name="primary"), "Duplicate"),
    (lambda r: r["splits"]["stages"][1].update(train_years=[2024, 2031]), "neither development"),
    (lambda r: r["comparison"].update(candidate="magic_forest"), "Unknown model"),
    (lambda r: r.pop("gates"), "missing sections"),
])
def test_invalid_protocols_are_rejected(proto, edit, match):
    r = raw(proto); edit(r)
    with pytest.raises(ProtocolError, match=match):
        validate(r)
