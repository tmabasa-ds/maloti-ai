"""Round 8, part A, as written down in docs/ROUND_8_DESIGN.md before any VIIRS value was compared with snow: a reader for the satellites
that carry on after Terra and Aqua, and a model that takes its readings from any satellite that has a reader."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from maloti import practice, round3, round4, round5, round6, round7
from maloti.protocol import Protocol
from maloti.round4 import BARE, CLOUDY, KEY, SNOW
from maloti.schemas import ContractError

LAST_TRAINED, SCORED = 2022, (2023, 2024)
MODIS_WEIGHT = 0.2
NOT_MEASURED = [*KEY, "sat", "pass_utc", "kind", "snow_share"]
MODIS_MAPS = [*practice.LOOK, *round3.WIDE, *round3.SINCE, *round3.NEAR, *round3.AQUA]  # straight from NASA's MODIS snow maps, so no other satellite can fill them
EYES = [c for c in round7.CANDIDATES["alike"] if c not in MODIS_MAPS]
SATELLITE = [*round4.READ, *round4.NEAR_READ, *round5.AMOUNT, *round5.TREND, *round6.DAILY, *round7.ALIKE, *practice.SEASON]


class ViirsReader:
    """Taught by Sentinel-2, one pass at a time, on every winter it has but the one it reads. With `modis`, the MODIS reader's readings
    teach it too, on days Sentinel-2 did not (docs/ROUND_9_DESIGN.md)."""

    def __init__(self, passes: pd.DataFrame, sentinel: pd.DataFrame, proto: Protocol, modis: pd.DataFrame | None = None):
        self.passes = passes.assign(date=pd.to_datetime(passes.date))
        if self.passes.date.dt.year.max() >= min(s.test_year for s in proto.stages):
            raise ContractError("Test winters must not be in the development data")
        self.inputs = [c for c in passes if c not in NOT_MEASURED]
        share = sentinel.assign(date=pd.to_datetime(sentinel.date))[[*KEY, "snow_share"]]
        self.taught = self.passes.merge(round4.seen_by(sentinel), on=KEY, validate="m:1").merge(share, on=KEY, validate="m:1")
        self.taught["weight"] = 1.0
        if modis is not None:
            m = modis.dropna(subset=["cloud", "amount"])
            m = m[KEY].assign(kind=np.where(m.y.isna(), CLOUDY, np.where(m.y == 1, SNOW, BARE)), snow_share=m.amount, weight=MODIS_WEIGHT)
            done = pd.MultiIndex.from_frame(self.taught[KEY])
            m = m[~pd.MultiIndex.from_frame(m[KEY]).isin(done)]
            self.taught = pd.concat([self.taught, self.passes.merge(m, on=KEY, validate="m:1")], ignore_index=True)
        self.settings = proto["models"]["boosting"]

    def models(self, without: int | None = None) -> tuple:
        """(what the view was, how much ground was white), taught on every winter but `without`."""
        t = self.taught if without is None else self.taught[self.taught.date.dt.year != without]
        clear = t[t.kind != CLOUDY]
        return (HistGradientBoostingClassifier(**self.settings, early_stopping=False).fit(t[self.inputs], t.kind, t.weight),
                HistGradientBoostingRegressor(**self.settings, early_stopping=False).fit(clear[self.inputs], clear.snow_share, clear.weight))

    def read_passes(self, winter: int, sats: tuple[str, ...] | None = None) -> pd.DataFrame:
        rows = self.passes[self.passes.date.dt.year == winter]
        return measure(self.models(winter), rows if sats is None else rows[rows.sat.isin(sats)], self.inputs)

    def read(self, winter: int, sats: tuple[str, ...] | None = None) -> pd.DataFrame:
        """One reading per site and day, for every day of the season. A day without a pass stays missing."""
        return by_day(self.read_passes(winter, sats), sorted(self.passes.site_id.unique()), pd.date_range(f"{winter}-05-01", f"{winter}-09-30"))


def measure(models: tuple, rows: pd.DataFrame, inputs: list[str]) -> pd.DataFrame:
    p, amount = models[0].predict_proba(rows[inputs]), models[1].predict(rows[inputs])
    return rows[[*KEY, "sat", "pass_utc", "angle"]].assign(cloud=p[:, CLOUDY], snow=p[:, SNOW] / np.maximum(p[:, SNOW] + p[:, BARE], 1e-9), amount=np.clip(amount, 0, 1))


def by_day(r: pd.DataFrame, sites: list[str], days: pd.DatetimeIndex) -> pd.DataFrame:
    """The passes of a day joined into one reading per site, the clearest counting most."""
    w = (1 - r.cloud).clip(lower=1e-6)
    g = r[KEY].assign(cloud=r.cloud, w=w, snow=r.snow * w, amount=r.amount * w).groupby(KEY)
    day = pd.DataFrame({"cloud": g.cloud.mean(), "snow": g.snow.sum() / g.w.sum(), "amount": g.amount.sum() / g.w.sum()})
    day = day.reindex(pd.MultiIndex.from_product([sites, days], names=KEY)).reset_index()
    return day.assign(y=np.where(day.cloud < 0.5, (day.snow >= 0.5).astype(float), np.nan))


def inputs(d: pd.DataFrame, read: pd.DataFrame, weather: pd.DataFrame, past: pd.DataFrame, sites: pd.DataFrame, proto: Protocol, columns: list[str]) -> pd.DataFrame:
    """The model's inputs for the winters in `read`, with every satellite value taken from `read` and nothing else."""
    winters = read.date.dt.year.unique()
    base = d[d.winter.isin(winters)].drop(columns=MODIS_MAPS).reset_index(drop=True)
    t = round5.with_amount(round4.with_reading(base, read, sites, proto), read, weather, sites, proto)
    t = round7.with_more(round6.with_days(t, read, proto), read, past, sites, proto)
    return t[[*KEY, "winter", *columns]]


def found(read: pd.DataFrame, sentinel: pd.DataFrame) -> dict:
    """What a reader makes of the mornings Sentinel-2 saw clearly."""
    m = read.merge(round4.seen_by(sentinel), on=KEY, validate="1:1")
    m = m[m.kind != CLOUDY]
    snow, bare = m[m.kind == SNOW], m[m.kind == BARE]
    return {"snowy": len(snow), "snowy_read_as_snow": float((snow.y == 1).mean()), "snowy_called_cloud": float(snow.y.isna().mean()), "bare": len(bare),
            "bare_read_as_snow": float((bare.y == 1).mean()), "right_when_snow": float((m[m.y == 1].kind == SNOW).mean())}


def first_rows(weather: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """The rows `inputs` starts from, made without any MODIS file: the forecast, the site and the time of year."""
    d = weather.merge(sites, on="site_id", validate="m:1")
    angle = 2 * np.pi * d.date.dt.day_of_year / 365.25
    return d.assign(season_sin=np.sin(angle), season_cos=np.cos(angle), site_snow_log=np.log1p(d.site_snow_mm), gefs_swe_log=np.log1p(d.gefs_swe_mm), winter=d.date.dt.year,
                    y=np.nan, **{c: 0.0 for c in MODIS_MAPS}).sort_values(["date", "site_id"], ignore_index=True)
