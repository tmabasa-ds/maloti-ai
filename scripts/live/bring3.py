"""Put version 3 of the snowfall model beside the other live models, in a form the pinned libraries of the live run can open. Nothing is taught again.

    python scripts/live/bring3.py          # needs pandas 3, which models/snowfall3 was made with; writes models/live/snowfall3/
"""
from __future__ import annotations

import json
import lzma
import pickle
from pathlib import Path

from maloti import live

MODELS = Path(__file__).resolve().parents[2] / "models"


def main() -> int:
    about = json.loads((MODELS / "snowfall3" / "model.json").read_text(encoding="utf-8"))
    made, _ = live.load(MODELS / "snowfall3")
    steps = {p: made[p][0] for p in live.PARTS3}
    for m in steps.values():
        m.sites = [str(s) for s in m.sites]  # a pandas 3 index does not open in pandas 2
    out = MODELS / "live" / "snowfall3"
    out.mkdir(parents=True, exist_ok=True)
    with lzma.open(out / "model.pkl.xz", "wb") as f:
        pickle.dump(steps, f, protocol=5)
    new = {"schema": "maloti.live-snowfall3/1", "sha256": live.sha256(out / "model.pkl.xz"), "made_from": about["sha256"], "taught_on": about["taught_on"],
           "second_step": live.second_step3(steps),
           "season_and_place": {p: {"inputs": m.shape, "mean": m.shape_mean.tolist(), "sd": m.shape_sd.tolist(), "weights": m.g[4:].tolist(),
                                    "places": dict(zip(m.sites, m.stays.tolist(), strict=True))} for p, m in steps.items()}}
    (out / "model.json").write_text(json.dumps(new, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
