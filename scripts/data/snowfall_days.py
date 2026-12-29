"""Daily snowfall chances for every site and winter, each from models that never saw that winter. Saved, not printed.

    python scripts/data/snowfall_days.py --gefs-dir /path/to/gefs --work /tmp/snowfall

Needs exam.pkl from `snowfall_run.py exam` in the same folder. Writes days.pkl there.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

from maloti import round7, snowfall
from maloti.protocol import load_protocol

sys.path.insert(0, str(Path(__file__).parent))
from practice_run import ROOT  # noqa: E402
from round7_run import Data  # noqa: E402
from snowfall_run import held_out, parts  # noqa: E402

MODELS = ("blend_days", "noaa", "season", "height_only")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gefs-dir", required=True)
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    proto = load_protocol(ROOT / "protocol" / "protocol.json")
    data = Data(a.gefs_dir, proto, round7.LAST_TAUGHT)
    d = snowfall.daily(data.weather, data.sites)
    records = {w: snowfall.windows(snowfall.looks_read(data.readers.read(w)), snowfall.MAX_DAYS) for w in (None, 2017, 2018, 2019)}
    p = held_out(d, records, proto, {n: v for n, v in parts(MODELS[0]).items() if n in MODELS})
    keep = ["site_id", "date", *MODELS]
    pd.concat([d[["site_id", "date"]].join(p)[keep], pd.read_pickle(a.work / "exam.pkl")[keep]], ignore_index=True).to_pickle(a.work / "days.pkl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
