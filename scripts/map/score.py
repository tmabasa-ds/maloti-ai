"""Part 1 of docs/SNOW_MAP_DESIGN.md: the model at places it never learned from, judged by Sentinel-2. Writes data/map/between_sites.json.

    python scripts/map/score.py --work W
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import DATA, ROOT, WINTERS, everyone  # noqa: E402

from maloti import blind, everywhere  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402

RIVALS = ["noaa", "ecmwf", "satellite"]
NEW_KM, LOWEST_M = 6.0, 1800.0
BANDS = [0, 1400, 1800, 2200, 2500, 2800, 3500]


def seen_at(places: pd.DataFrame, box: Path) -> pd.DataFrame:
    """What Sentinel-2 saw in each place's circle: one row per place and day with 70% of it clear."""
    p, i = everywhere.cells_near(places)
    n = np.bincount(p, minlength=len(places))
    with np.load(box) as z:
        parts = []
        for day, cells in zip(z["dates"], z["cells"], strict=True):
            c = cells.ravel()[i]
            seen, snow = np.bincount(p, c > 0, len(places)) / n, np.bincount(p, c == 2, len(places)) / n
            k = seen >= 0.7
            parts.append(pd.DataFrame({"site_id": places.site_id.to_numpy()[k], "date": pd.Timestamp(str(day)), "snow_share": snow[k]}))
    d = pd.concat(parts, ignore_index=True)
    return d.assign(y=(d.snow_share >= 0.05).astype(int))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    u = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    sites, places = everyone()
    truth = seen_at(pd.concat([sites, places], ignore_index=True), a.work / "s2_box.npz")
    old = pd.read_csv(DATA / "blind" / "sentinel2.csv.gz", parse_dates=["date"])
    m = truth.merge(old[old.valid_fraction >= 0.7], on=["site_id", "date"], suffixes=("", "_old"))
    print(f"Against the record at the sites: {len(m)} shared mornings, same answer on {(m.y == (m.snow_share_old >= 0.05)).mean():.1%}")
    q = pd.concat([pd.read_pickle(a.work / f"chances_{w}.pkl") for w in WINTERS], ignore_index=True)
    p = q.merge(truth, on=["site_id", "date"], validate="1:1").dropna(subset=["ecmwf"]).rename(columns={"maloti": blind.MODEL}).assign(winter=lambda f: f.date.dt.year)
    p = p.merge(pd.concat([sites.assign(site_km=0.0), places])[["site_id", "elevation_m", "site_km"]], on="site_id")
    at_sites, p = p[p.site_id.isin(sites.site_id)], p[~p.site_id.isin(sites.site_id)]
    new = p[(p.site_km >= NEW_KM) & (p.elevation_m >= LOWEST_M)]
    rec: dict = {"schema": "maloti.snow-map/1", "new_ground": blind.judge(new, RIVALS, u), "places": int(new.site_id.nunique()), "all_places": blind.judge(p[p.elevation_m >= LOWEST_M], RIVALS, u),
                 "at_the_sites": blind.judge(at_sites, RIVALS, u), "bands": []}
    for lo, hi in zip(BANDS, BANDS[1:], strict=False):
        g = p[(p.elevation_m > lo) & (p.elevation_m <= hi)]
        s, y = g[blind.MODEL], g.y
        rec["bands"].append({"from": lo, "to": hi, "places": int(g.site_id.nunique()), "mornings": len(g), "seen": float(y.mean()), "said": float(s.mean()),
                             "removed": {r: float(1 - ((s - y) ** 2).sum() / ((g[r] - y) ** 2).sum()) for r in RIVALS},
                             "mapped": bool(0.67 <= s.mean() / max(y.mean(), 1e-9) <= 1.5 or (y.mean() < 0.01 and s.mean() < 0.02))})
    j = rec["new_ground"]
    ratio, calls = j["said"][blind.MODEL] / j["seen"], j["calls"][blind.MODEL]
    rec["holds"] = {"less_error": all(j["over"][r]["difference_95pct"][0] > 0 for r in RIVALS), "calls": bool(calls["right"] >= 0.7 and calls["caught"] >= 0.5), "level": bool(0.8 <= ratio <= 1.25)}
    (DATA / "map" / "between_sites.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    for k in ("new_ground", "all_places", "at_the_sites"):
        j = rec[k]
        print(f"\n{k}: {j['mornings']} mornings, {j['snowy']} snowy on {j['snowy_days']} days, seen {j['seen']:.3f}, said {j['said'][blind.MODEL]:.3f}, calls {j['calls'][blind.MODEL]}")
        for r in RIVALS:
            print("  less error than", r, f"{j['over'][r]['removed']:.1%}", np.round(j["over"][r]["removed_95pct"], 3),
                  {w: round(v["removed"][r], 2) for w, v in j["by_winter"].items()}, j["calls"][r])
    print(pd.DataFrame(rec["bands"]).to_string())
    print("HOLDS:", rec["holds"])
    p.to_pickle(a.work / "judged.pkl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
