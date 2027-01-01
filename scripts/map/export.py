"""The snow map's mornings for the website, by a fixed rule: every morning of 2025 and 2026 on which Sentinel-2 saw at least 90% of the ground
above 1,800 m and snow on at least 200 km2 of it.

    python scripts/map/export.py --work W

Writes web/public/map/DATE.png (red: the chance, green: where the satellite saw snow, blue: where it saw cloud) and web/data/map.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fine import LOWEST_M, MODEL, seen, weather  # noqa: E402
from run import DATA, ROOT, WINTERS, everyone  # noqa: E402
from second import remembered  # noqa: E402

from maloti import fine, looks  # noqa: E402
from maloti.everywhere import CELL_M, NX, NY  # noqa: E402

CLEAR, SNOW_KM2 = 0.9, 200
KM2 = (CELL_M / 1000) ** 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--shown", required=True, help="the morning the page opens on")
    a = ap.parse_args(argv)
    places, ground, both_steps = everyone()[1], fine.Ground.load(), tuple(fine.load(MODEL, n)[0] for n in ("fine", "second"))
    second = json.loads((DATA / "map" / "second.json").read_text())
    if not second["used"]:
        raise SystemExit("version 2 did not pass")
    score = json.loads((DATA / "map" / "between_sites.json").read_text())
    out, high, days = ROOT / "web" / "public" / "map", ground.high(LOWEST_M), []
    every = np.flatnonzero(high)
    for w in WINTERS:
        q = pd.read_pickle(a.work / f"chances_{w}.pkl")
        q, wx = {d: g.set_index("site_id").reindex(places.site_id).maloti.to_numpy() for d, g in q.groupby("date")}, weather(DATA / "blind" / f"gefs_{w}.npz", places)
        known = {d: v for d, v in remembered(a.work, w, places, ground, every) if d in q}
        for day, cells in seen(a.work / "s2_box.npz", (w,)):
            cells = cells.ravel()
            if (cells[high] > 0).mean() < CLEAR or (cells[high] == 2).sum() * KM2 < SNOW_KM2 or day not in q:
                continue
            c = ground.spread(q[day])
            c[every] *= looks.share(*both_steps, np.column_stack([ground.inputs(every, day, wx[day]), known[day]]))
            c = np.where(high, np.clip(c, 0, 1), 0)
            both = high & (cells > 0)
            snow, said = cells == 2, c >= 0.5
            Image.fromarray(np.stack([np.round(c * 255), 255 * (snow & high), 255 * ((cells == 0) & high)], -1).astype("uint8").reshape(NY, NX, 3)).save(out / f"{day:%Y-%m-%d}.png", optimize=True)
            days.append({"date": f"{day:%Y-%m-%d}", "said_km2": round(float(c[both].sum() * KM2), -1), "seen_km2": round(float((snow & both).sum() * KM2), -1),
                         "right": round(float((snow & said & both).sum() / max(1, (said & both).sum())), 3), "found": round(float((snow & said & both).sum() / (snow & both).sum()), 3)})
            print(days[-1])
    for f in out.glob("20*.png"):
        if f.stem not in {d["date"] for d in days}:
            f.unlink()
    j = score["new_ground"]
    (ROOT / "web" / "data" / "map.json").write_text(json.dumps({"schema": "maloti.map-site/1", "shown": a.shown, "fine": True, "days": days,
        "squares": {k: second["maps"]["two"][k] for k in ("right", "found")}, "places": score["places"],
        "mornings": j["mornings"],
        "seen": j["snowy"],
        "calls": {n: {k: j["calls"][m][k] for k in ("right", "caught")} for n, m in (("maloti", "alike"), ("noaa", "noaa"), ("ecmwf", "ecmwf"), ("satellite", "satellite"))},
        "removed": {r: v["removed"] for r, v in j["over"].items()}, "range": {r: v["removed_95pct"] for r, v in j["over"].items()}}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
