"""The snow map's mornings for the website, by a fixed rule: every morning of 2025 and 2026 on which Sentinel-2 saw at least 90% of the ground
above 1,800 m and snow on at least 200 km2 of it.

    python scripts/map/export.py --work W --far F --shown 2026-08-13

Writes web/public/map/DATE.png, and DATE-2.png and DATE-3.png for the longer leads that passed
(data/map/days.json), (red: the chance, green: where the satellite saw snow, blue: where it saw cloud) and web/data/map.json.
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
import days as longer  # noqa: E402
from fine import LOWEST_M, MODEL, seen, weather  # noqa: E402
from run import DATA, ROOT, WINTERS, everyone  # noqa: E402
from second import remembered  # noqa: E402

from maloti import fine, looks  # noqa: E402
from maloti.everywhere import CELL_M, NX, NY  # noqa: E402

CLEAR, SNOW_KM2 = 0.9, 200
KM2 = (CELL_M / 1000) ** 2


def draw(a, lead: int, out: Path) -> list[dict]:
    """The mornings of the rule at one lead: a picture each, and how the forecast did."""
    places, ground = everyone()[1], fine.Ground.load()
    if lead == 1:
        both_steps = tuple(fine.load(MODEL, n)[0] for n in ("fine", "second"))
    else:
        both_steps = fine.load(MODEL, f"squares_{lead}")[0]
    high, days = ground.high(LOWEST_M), []
    every = np.flatnonzero(high)
    for w in WINTERS:
        q = pd.read_pickle(a.work / f"chances{'' if lead == 1 else lead}_{w}.pkl")
        q = {d: g.set_index("site_id").reindex(places.site_id).maloti.to_numpy() for d, g in q.groupby("date")}
        near, far = longer.noaa_of(a, w)
        wx = weather(near, places) if lead == 1 else weather(near, places, lead, far)
        known = {d + pd.Timedelta(days=lead - 1): v for d, v in remembered(a.work, w, places, ground, every) if d + pd.Timedelta(days=lead - 1) in q}
        for day, cells in seen(a.work / "s2_box.npz", (w,)):
            cells = cells.ravel()
            if (cells[high] > 0).mean() < CLEAR or (cells[high] == 2).sum() * KM2 < SNOW_KM2 or day not in q:
                continue
            c = ground.spread(q[day])
            c[every] *= looks.share(*both_steps, np.column_stack([ground.inputs(every, day, wx[day]), known[day]]))
            c = np.where(high, np.clip(c, 0, 1), 0)
            both = high & (cells > 0)
            snow, said = cells == 2, c >= 0.5
            name = f"{day:%Y-%m-%d}" + ("" if lead == 1 else f"-{lead}")
            Image.fromarray(np.stack([np.round(c * 255), 255 * (snow & high), 255 * ((cells == 0) & high)], -1).astype("uint8").reshape(NY, NX, 3)).save(out / f"{name}.png", optimize=True)
            days.append({"date": f"{day:%Y-%m-%d}", "said_km2": round(float(c[both].sum() * KM2), -1), "seen_km2": round(float((snow & both).sum() * KM2), -1),
                         "right": round(float((snow & said & both).sum() / max(1, (said & both).sum())), 3), "found": round(float((snow & said & both).sum() / (snow & both).sum()), 3)})
            print(lead, days[-1], flush=True)
    return days


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--shown", required=True, help="the morning the page opens on")
    ap.add_argument("--far", type=Path, help="gefs_far_YYYY.npz, for the longer leads")
    a = ap.parse_args(argv)
    a.gefs_dir = None
    second = json.loads((DATA / "map" / "second.json").read_text())
    if not second["used"]:
        raise SystemExit("version 2 did not pass")
    score = json.loads((DATA / "map" / "between_sites.json").read_text())
    out, file = ROOT / "web" / "public" / "map", DATA / "map" / "days.json"
    ahead = json.loads(file.read_text()) if a.far and file.exists() else {"shown": []}
    days = draw(a, 1, out)
    for lead in ahead["shown"]:
        got = {d["date"]: d for d in draw(a, lead, out)}
        if set(got) != {d["date"] for d in days}:
            raise SystemExit(f"lead {lead} has other mornings")
        for d in days:
            d.setdefault("ahead", {})[str(lead)] = {k: got[d["date"]][k] for k in ("said_km2", "right", "found")}
    for f in out.glob("20*.png"):
        if f.stem[:10] not in {d["date"] for d in days} or f.stem[11:] not in {"", *map(str, ahead["shown"])}:
            f.unlink()
    j = score["new_ground"]
    (ROOT / "web" / "data" / "map.json").write_text(json.dumps({"schema": "maloti.map-site/1", "shown": a.shown, "fine": True, "days": days,
        "squares": {k: second["maps"]["two"][k] for k in ("right", "found")}, "places": score["places"],
        "mornings": j["mornings"],
        "seen": j["snowy"],
        "calls": {n: {k: j["calls"][m][k] for k in ("right", "caught")} for n, m in (("maloti", "alike"), ("noaa", "noaa"), ("ecmwf", "ecmwf"), ("satellite", "satellite"))},
        "removed": {r: v["removed"] for r, v in j["over"].items()}, "range": {r: v["removed_95pct"] for r, v in j["over"].items()},
        "ahead": {str(k): {"places": {x: ahead["leads"][str(k)]["places"]["calls"]["alike"][x] for x in ("right", "caught")},
                           "squares": {x: ahead["leads"][str(k)]["squares"]["maps"]["two"][x] for x in ("right", "found")},
                           "removed": {r: v["removed"] for r, v in ahead["leads"][str(k)]["places"]["over"].items()},
                           "range": {r: v["removed_95pct"] for r, v in ahead["leads"][str(k)]["places"]["over"].items()}} for k in ahead["shown"]}}, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
