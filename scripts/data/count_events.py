"""Snow events per season under the protocol label rule, and agreement with the Earth Engine labels where both exist.

    python scripts/data/count_events.py data/dev_earlier/*.csv --reference data/dev2024/maloti_snow_2024.csv
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def labels(obs: pd.DataFrame, share_col: str, ep: dict) -> pd.Series:
    frac = obs[share_col] / obs.valid_fraction.replace(0, np.nan)
    ok = obs.valid_fraction.ge(ep["valid_fraction_min"]) & frac.notna()
    return pd.Series(np.where(ok, (frac >= ep["snow_fraction_min"]).astype(float), np.nan), index=obs.index)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--reference", help="Earth Engine label file to compare against on shared site-days")
    a = ap.parse_args(argv)
    ep = json.loads((ROOT / "protocol" / "protocol.json").read_text(encoding="utf-8"))["endpoint"]
    obs = pd.concat([pd.read_csv(f) for f in a.files], ignore_index=True)
    obs["year"] = pd.to_datetime(obs.date).dt.year
    obs["y40"] = labels(obs, "snow_pixel_share", ep)
    obs["y10"] = labels(obs, "snow_pixel_share_ndsi10", ep)
    t = obs.groupby("year").agg(site_days=("y40", "size"), clear=("y40", lambda s: int(s.notna().sum())),
                                events_ndsi40=("y40", "sum"), events_ndsi10=("y10", "sum"),
                                event_days_ndsi40=("y40", lambda s: int(obs.loc[s.index][s.eq(1)].date.nunique())))
    t[["events_ndsi40", "events_ndsi10"]] = t[["events_ndsi40", "events_ndsi10"]].astype(int)
    lines = ["| Season | Site-days | Clear | Events NDSI 0.4 | Dates with an event | Events NDSI 0.1 |", "|---|---|---|---|---|---|"]
    lines += [f"| {y} | {r.site_days} | {r.clear} | {r.events_ndsi40} | {r.event_days_ndsi40} | {r.events_ndsi10} |" for y, r in t.iterrows()]
    out = "\n".join(lines)
    if a.reference:
        ref = pd.read_csv(a.reference)
        ref["r40"] = labels(ref, "snow_pixel_share", ep)
        ref["r10"] = labels(ref, "snow_pixel_share_ndsi10", ep)
        m = obs.merge(ref[["site_id", "date", "r40", "r10", "valid_fraction"]], on=["site_id", "date"], suffixes=("", "_ref"))
        both = m.dropna(subset=["y40", "r40"])
        clear_agree = float((m.y40.notna() == m.r40.notna()).mean()) if len(m) else float("nan")
        out += (f"\n\nAgainst Earth Engine ({len(m)} shared site-days): clear/cloudy call agrees {clear_agree:.1%}; "
                f"on {len(both)} site-days clear in both, NDSI 0.4 label agrees {(both.y40 == both.r40).mean():.1%} "
                f"(events here {int(both.y40.sum())}, Earth Engine {int(both.r40.sum())}); NDSI 0.1 label agrees "
                f"{(both.y10 == both.r10).mean():.1%} (events here {int(both.y10.sum())}, Earth Engine {int(both.r10.sum())}). "
                f"Valid-fraction mean absolute gap {float((m.valid_fraction - m.valid_fraction_ref).abs().mean()):.3f}.")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
