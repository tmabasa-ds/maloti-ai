"""Tomorrow's snow map: read the day's VIIRS images over the whole range and add them to the forecasts that the live run has already fetched.

    python scripts/map/tomorrow.py --live live --store map --models models/live

`live` is a checkout of the branch `live` and is only read. `map` is a checkout of the branch `map`: readings/DAY.csv.gz (what the snow reader made
of each place that day), looks/DAY.npz (that day's pixels laid on the 500 m squares), days/DAY.png (red: the chance as 0 to 255, blue: ground not
covered) and latest.json. A map is made once and not replaced. It uses the models of the live run and changes nothing in it.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "live"), str(Path(__file__).resolve().parents[1] / "data")]
from daily import DATA, GROUNDS, join_runs  # noqa: E402  (scripts/live/daily.py)
from viirs_box import read_day  # noqa: E402

from maloti import everywhere, fine, live, looks, round8, snow_map  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "data" / "map"


def readings(job) -> str:
    """The snow reader's answer for every place and pass of one day, and the day's pixels on the squares."""
    day, store, models = job
    to, cells_to = store / "readings" / f"{day:%Y-%m-%d}.csv.gz", store / "looks" / f"{day:%Y-%m-%d}.npz"
    if to.exists() and cells_to.exists():
        return "there"
    taught, _ = live.load(models)
    sites, places = pd.read_csv(DATA / "sites.csv"), pd.read_csv(MAP / "places.csv.gz")
    both = pd.concat([sites, places], ignore_index=True)
    with tempfile.TemporaryDirectory() as tmp:
        got = []
        for sat in live.SATS:
            print(sat, day.date(), read_day(sat, day, Path(tmp)), flush=True)
            t = everywhere.passes_of(Path(tmp) / f"{sat}_{day:%Y-%m-%d}.npz", both)
            if len(t):
                got.append(round8.measure(taught.reader, t, taught.reader_inputs))
        out = pd.concat(got, ignore_index=True) if got else pd.DataFrame(columns=["site_id", "date", "sat", "pass_utc", "angle", "cloud", "snow", "amount"])
        ground = fine.Ground.load()
        look = looks.one_day([Path(tmp) / f"{s}_{day:%Y-%m-%d}.npz" for s in live.SATS], out, places, ground, np.flatnonzero(ground.high(snow_map.LOWEST_M)))
    np.savez_compressed(cells_to, **{k: v.astype("float16") for k, v in look.items()})
    out.drop(columns="angle").round(4).to_csv(to, index=False, compression={"method": "gzip", "mtime": 0})
    return "read"


def make(a, target: pd.Timestamp) -> str:
    out = a.store / "days" / f"{target:%Y-%m-%d}.png"
    if out.exists():
        return "done already"
    eve = target - pd.Timedelta(days=1)
    if not (a.live / "forecasts" / f"{eve:%Y-%m-%d}.npz").exists():
        return "waiting for the live run"
    for d in ("readings", "looks", "days"):
        (a.store / d).mkdir(parents=True, exist_ok=True)
    runs = pd.date_range(live.first_run(target), eve)
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(readings, [(d, a.store, a.models) for d in runs]))
    taught, about = live.load(a.models)
    sites, places = pd.read_csv(DATA / "sites.csv"), pd.read_csv(MAP / "places.csv.gz")
    r = pd.concat([pd.read_csv(a.store / "readings" / f"{d:%Y-%m-%d}.csv.gz") for d in runs], ignore_index=True).assign(date=lambda t: pd.to_datetime(t.date))
    read = round8.by_day(r, [*sites.site_id, *places.site_id], pd.date_range(runs[0] + pd.Timedelta(days=1), target))
    ground, second = fine.Ground.load(), tuple(fine.load(ROOT / "models" / "map", n)[0] for n in ("fine", "second"))
    cells = np.flatnonzero(ground.high(snow_map.LOWEST_M))
    each = {d: g.set_index("site_id").reindex(places.site_id) for d, g in round8.by_day(r, list(places.site_id), runs).groupby("date")}
    memory = looks.Memory(len(cells))
    for d in runs:
        with np.load(a.store / "looks" / f"{d:%Y-%m-%d}.npz") as z:
            look = {k: z[k].astype("float32") for k in z.files}
        memory.add(look, **{n: ground.spread(each[d][n].to_numpy(float))[cells].astype("float32") for n in ("amount", "snow")})
    with tempfile.TemporaryDirectory() as tmp:
        join_runs(a.live, runs, Path(tmp) / "gefs.npz")
        grounds = {"noaa": pd.read_csv(DATA / f"{GROUNDS['noaa']}_orography.csv", index_col=0).to_numpy()}
        c = snow_map.cells(taught, second, target, read, Path(tmp) / "gefs.npz", grounds, sites, places, ground, memory.inputs())
    v = np.stack([np.round(np.nan_to_num(c) * 255), 0 * c, np.where(np.isnan(c), 255, 0)], -1)
    Image.fromarray(np.nan_to_num(v).astype("uint8").reshape(everywhere.NY, everywhere.NX, 3)).save(out, optimize=True)
    said = float(np.nansum(c)) * (everywhere.CELL_M / 1000) ** 2
    (a.store / "latest.json").write_text(json.dumps({"schema": "maloti.map-live/1", "for": f"{target:%Y-%m-%d}", "kind": live.kind(target), "made_at": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M:%SZ}",
                                                     "said_km2": round(said, -1), "newest_image": str(r.date.max().date()) if len(r) else None, "model": about["sha256"]}, indent=1) + "\n")
    print(f"{target.date()}: snow expected on {said:.0f} km2, highest chance {np.nanmax(c):.0%}")
    return "made"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for n in ("live", "store", "models"):
        ap.add_argument(f"--{n}", type=Path, required=True)
    ap.add_argument("--for", dest="target", help="the morning, tomorrow unless given")
    a = ap.parse_args(argv)
    target = pd.Timestamp(a.target) if a.target else pd.Timestamp.now("UTC").tz_localize(None).normalize() + pd.Timedelta(days=1)
    print(make(a, live.check_day(target)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
