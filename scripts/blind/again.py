"""Anyone can run this: the blind test's chances worked out again from the committed files, compared with the published result. Decides nothing.
Then a few questions asked after the result was known, for docs/BLIND_TEST_RESULTS.md.

    python scripts/blind/again.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from run import DATA, GROUNDS, RESULT, ROOT  # noqa: E402

from maloti import ai_weather as aw  # noqa: E402
from maloti import blind, live, mountain, round3  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402


def main() -> int:
    proto, held, sites = load_protocol(ROOT / "protocol" / "protocol.json"), ROOT / "data" / "blind", pd.read_csv(DATA / "sites.csv")
    got = {n: pd.read_csv(held / f"{n}.csv.gz") for n in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua", "sentinel2")}
    ground = {s: pd.read_csv(DATA / f"{g}_orography.csv", index_col=0).to_numpy() for s, g in GROUNDS.items()}
    weather = pd.concat([mountain.season_features(held / f"gefs_{w}.npz", sites, ground["noaa"]) for w in blind.WINTERS], ignore_index=True)
    p, _ = blind.chances(blind.load(), weather, {k: got[k] for k in ("labels_terra", "labels_aqua", "raw_terra", "raw_aqua")}, sites, proto)
    taught, _ = live.load(ROOT / "models" / "live")
    days = pd.concat([blind.agencies(taught, weather[weather.date.dt.year == w].reset_index(drop=True),
                                     {s: aw.load(held / f"{f}_{w}.npz", test_winters=True) for s, f in (("ecmwf", "ifs"), ("ecmwf_ens", "ens"))}, sites, ground) for w in blind.WINTERS])
    p = p.merge(days[[*live.KEY, "ecmwf", "ecmwf_ens"]], on=live.KEY, how="left", validate="1:1")
    u, published = proto["uncertainty"], json.loads(RESULT.read_text(encoding="utf-8"))
    for k, q in {"own_record": p[p.y.notna()].astype({"y": int}), "sentinel2": round3.referee(p, got["sentinel2"])}.items():
        j = blind.judge(q, [*blind.PASS_RIVALS, blind.AS_IT_COMES, blind.NO_TERRAIN], u)
        apart = max(abs(j["error"][n] - published["judges"][k]["error"][n]) for n in j["error"])
        print(f"\n{k}: largest difference from the published errors {apart:.1e}")
        print("  snowy and clear mornings by month", {m: (int(g.y.sum()), len(g)) for m, g in q.groupby(q.date.dt.strftime("%Y-%m"))})
        week = q.winter * 100 + q.date.dt.day_of_year // 7
        for r in (*blind.PASS_RIVALS, "ecmwf", "ecmwf_ens"):
            best = ((q[r] - q.y) ** 2 - (q[blind.MODEL] - q.y) ** 2).groupby(week).sum().sort_values(ascending=False).index
            parts = {**{str(w): q[q.winter == w] for w in blind.WINTERS}, "without the best week": q[~week.isin(best[:1])], "without the best three": q[~week.isin(best[:3])]}
            for name, g in parts.items():
                v = blind.versus(g, r, u["bootstrap_draws"], u["seed"])
                print(f"  over {r}, {name}: {v['removed']:+.0%} {np.round(v['removed_95pct'], 2)}")
    print("\nsaid 50% or more, Sentinel-2:", published["judges"]["sentinel2"]["calls"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
