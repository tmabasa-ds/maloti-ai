"""Write web/data/blind_charts.json: figures for the website's charts of the blind test, worked out again from the committed files.
Nothing is chosen or tuned here. Takes about a minute.

    python scripts/site/blind_charts.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "blind"))
from run import DATA, GROUNDS, RESULT  # noqa: E402

from maloti import blind, mountain, round3  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402


def main() -> int:
    proto, held, sites = load_protocol(ROOT / "protocol" / "protocol.json"), ROOT / "data" / "blind", pd.read_csv(DATA / "sites.csv")
    got = {n: pd.read_csv(held / f"{n}.csv.gz") for n in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "sentinel2")}
    ground = pd.read_csv(DATA / f"{GROUNDS['noaa']}_orography.csv", index_col=0).to_numpy()
    weather = pd.concat([mountain.season_features(held / f"gefs_{w}.npz", sites, ground) for w in blind.WINTERS], ignore_index=True)
    p, _ = blind.chances(blind.load(), weather, {k: got[k] for k in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua")}, sites, proto)
    q = round3.referee(p, got["sentinel2"])
    published = json.loads(RESULT.read_text(encoding="utf-8"))["judges"]["sentinel2"]
    err = lambda g, m: float(((g[m] - g.y) ** 2).mean())  # noqa: E731
    if len(q) != published["mornings"] or abs(err(q, blind.MODEL) - published["error"][blind.MODEL]) > 1e-6:
        raise SystemExit("these figures do not match the published blind test")
    who = {"maloti": blind.MODEL, "noaa_terrain": blind.NOAA}
    bin_ = np.minimum((q[blind.MODEL] * 5).astype(int), 4)
    # worked out after the test: Maloti's line raised until it raises no more false alarms than NOAA did at 50%
    y = q.y == 1
    allowed = int(((q[blind.NOAA] >= 0.5) & ~y).sum())
    line = min(t for t in np.unique(q[blind.MODEL]) if ((q[blind.MODEL] >= t) & ~y).sum() <= allowed)
    matched = {"line": round(float(line), 4), "false": int(((q[blind.MODEL] >= line) & ~y).sum()), "found": int(((q[blind.MODEL] >= line) & y).sum())}
    out = {"schema": "maloti.blind-charts/1", "matched": matched,
           "reliability": [{"low": b / 5, "n": len(g), "said": round(float(g[blind.MODEL].mean()), 4), "seen": round(float(g.y.mean()), 4)} for b, g in q.groupby(bin_)],
           "months": [{"month": int(m), "n": len(g), "snowy": int(g.y.sum()), **{k: round(float(((g[c] >= 0.5) & (g.y == 1)).sum() / g.y.sum()), 4) for k, c in who.items()}}
                      for m, g in q.groupby(pd.to_datetime(q.date).dt.month)]}
    path = ROOT / "web" / "data" / "blind_charts.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(path.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
