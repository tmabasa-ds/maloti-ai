"""Do the two Landsat archives tell the same story? Collection 1 (Google) against Collection 2 (Planetary Computer) on 2018 and 2019.

    python scripts/data/landsat_archives.py

Satellite against satellite: no forecast model is involved and no exam winter is read. docs/ROUND_7_DESIGN.md asks for at least 98% agreement.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[2] / "data" / "practice"
SNOWY, CLEAR, NEEDED = 0.05, 0.7, 0.98


def compare(old: pd.DataFrame, new: pd.DataFrame) -> dict:
    m = old.merge(new, on=["site_id", "date"], suffixes=("_1", "_2"))
    both = m[(m.valid_fraction_1 >= CLEAR) & (m.valid_fraction_2 >= CLEAR)]
    a, b = both.snow_share_1 >= SNOWY, both.snow_share_2 >= SNOWY
    return {"shared_mornings": len(m), "clear_in_both": len(both), "clear_old_only": int(((m.valid_fraction_1 >= CLEAR) & (m.valid_fraction_2 < CLEAR)).sum()),
            "clear_new_only": int(((m.valid_fraction_1 < CLEAR) & (m.valid_fraction_2 >= CLEAR)).sum()), "snow_both": int((a & b).sum()), "snow_old_only": int((a & ~b).sum()),
            "snow_new_only": int((~a & b).sum()), "agree": float((a == b).mean()), "needed": NEEDED, "holds": bool((a == b).mean() >= NEEDED)}


def main() -> int:
    old, new = (pd.read_csv(DATA / f"{n}.csv.gz") for n in ("landsat", "landsat_c2_2018_2019"))
    rec = compare(old, new)
    (DATA / "landsat_archives.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(rec)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
