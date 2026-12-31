"""Asked after the snow map's test, to try to break it (docs/SNOW_MAP_RESULTS.md). Decides nothing.

    python scripts/map/attack.py --work W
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
from score import LOWEST_M, NEW_KM, RIVALS  # noqa: E402

from maloti import blind  # noqa: E402
from maloti.protocol import load_protocol  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    u = load_protocol(ROOT / "protocol" / "protocol.json")["uncertainty"]
    p = pd.read_pickle(a.work / "judged.pkl")
    p = p[(p.site_km >= NEW_KM) & (p.elevation_m >= LOWEST_M)]
    looks = []
    for w in WINTERS:  # the last clear reading up to the day before, at most seven days old
        r = pd.read_pickle(a.work / f"read_{w}.pkl")
        r = r[r.site_id.isin(p.site_id.unique())].sort_values(["site_id", "date"])
        r["last"], r["when"] = r.y, r.date.where(r.y.notna())
        g = r.groupby("site_id")
        r["last"], r["when"] = g["last"].ffill().groupby(r.site_id).shift(1), g["when"].ffill().groupby(r.site_id).shift(1)
        looks.append(r[["site_id", "date", "last", "when"]])
    p = p.merge(pd.concat(looks), on=["site_id", "date"], how="left")
    age = (p.date - p.when).dt.days
    week = p.date.dt.year * 100 + p.date.dt.day_of_year // 7
    gain = ((p.noaa - p.y) ** 2 - (p[blind.MODEL] - p.y) ** 2).groupby(week).sum().sort_values(ascending=False)
    cuts = {"bare at the last clear look": (p["last"] == 0) & (age <= 7), "snowy at the last clear look": (p["last"] == 1) & (age <= 7), "last clear look is two days old or more": age >= 2,
            "without the best three weeks": ~week.isin(gain.index[:3]), "10 km or more from every site": p.site_km >= 10}
    rec = {}
    for name, k in cuts.items():
        j = blind.judge(p[k], RIVALS, u)
        rec[name] = {"mornings": j["mornings"], "snowy": j["snowy"], "days": j["snowy_days"], "calls": j["calls"],
                     "over": {r: {"removed": v["removed"], "range": v["removed_95pct"]} for r, v in j["over"].items()}}
        print(f"\n{name}: {j['mornings']} mornings, {j['snowy']} snowy on {j['snowy_days']} days, seen {j['seen']:.3f} said {j['said'][blind.MODEL]:.3f}",
              {k: round(v, 2) for k, v in j["calls"][blind.MODEL].items()})
        for r, v in j["over"].items():
            print("  ", r, f"{v['removed']:.0%}", np.round(v["removed_95pct"], 2), {k: round(x, 2) for k, x in j["calls"][r].items()})
    (DATA / "map" / "attack.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
