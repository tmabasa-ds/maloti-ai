import shutil
from pathlib import Path

import pytest

from maloti.protocol import load_protocol
from maloti.synthetic import synthetic_data
from maloti.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL_PATH = ROOT / "protocol" / "protocol.json"


@pytest.fixture(scope="session")
def proto():
    return load_protocol(PROTOCOL_PATH)


@pytest.fixture(scope="session")
def synth():
    s, o, w = synthetic_data()
    return s, o, w


@pytest.fixture
def data(synth):
    s, o, w = synth
    return s.copy(), o.copy(), w.copy()


@pytest.fixture
def ws(tmp_path):
    """An isolated workspace with a copy of the real protocol."""
    w = Workspace.at(tmp_path)
    w.protocol_path.parent.mkdir(parents=True)
    shutil.copyfile(PROTOCOL_PATH, w.protocol_path)
    return w


def write_inputs(ws, s, o, w):
    d = ws.root / "data"
    d.mkdir(exist_ok=True)
    s.to_csv(d / "sites.csv", index=False)
    o.to_csv(d / "obs.csv", index=False)
    w.to_csv(d / "weather.csv", index=False)
    return d / "sites.csv", [d / "obs.csv"], [d / "weather.csv"]
