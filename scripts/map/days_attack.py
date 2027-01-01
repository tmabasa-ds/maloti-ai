"""Asked after the test of the maps two and three days ahead, to try to break it (docs/SNOW_MAP_DAYS_RESULTS.md). Decides nothing.

    python scripts/map/days_attack.py --work W       (after `days.py score`) -> data/map/days_attack.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import DATA, ROOT, WINTERS  # noqa: E402

from maloti.blind import MODEL  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    u, rec = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"], {}
    for lead in (2, 3):
        p = pd.read_pickle(a.work / f"judged{lead}.pkl")
        y, week, names = p.y.astype(float), p.date.dt.year * 100 + p.date.dt.day_of_year // 7, [MODEL, "noaa", "satellite"]
        err = pd.DataFrame({n: (p[n] - y) ** 2 for n in names})
        best = (err.noaa - err[MODEL]).groupby(week).sum().nlargest(3).index
        cuts = {"all": y == y, **{str(w): p.winter == w for w in WINTERS}, "satellites expect bare ground": p.satellite < 0.5, "satellites expect snow": p.satellite >= 0.5,
                "without the best three weeks": ~week.isin(best)}
        rec[lead] = {}
        for name, k in cuts.items():
            b = err[k].groupby(week[k]).sum().to_numpy()
            s = b[np.random.default_rng(u["seed"]).integers(len(b), size=(u["bootstrap_draws"], len(b)))].sum(1)
            r = {"place_mornings": int(k.sum()), "snowy": int(y[k].sum()), "said_over_seen": float(p[MODEL][k].sum() / y[k].sum())}
            for i, n in enumerate(names[1:], 1):
                r[n] = {"removed": float(1 - b[:, 0].sum() / b[:, i].sum()), "range": [float(v) for v in np.quantile(1 - s[:, 0] / s[:, i], [0.025, 0.975])]}
            for n in names:
                c = p[n][k] >= 0.5
                r[f"calls_{n}"] = {"right": float(y[k][c].mean()) if c.any() else None, "found": float(y[k][c].sum() / y[k].sum())}
            rec[lead][name] = r
            print(lead, name, json.dumps(r))
    (DATA / "map" / "days_attack.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
