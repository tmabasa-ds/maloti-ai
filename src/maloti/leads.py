"""Snow on the ground two to five days ahead, as docs/LEAD_TIMES_DESIGN.md says. The model and its rivals are those of the blind test, taught
once for each lead. Lead L means NOAA's run of 00 UTC on day D-L and no satellite image later than day D-L-1, for the morning of day D."""
from __future__ import annotations

import copy

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from maloti import blind, ecmwf_rival, practice, review, round3, round4, round5, round6, round7
from maloti.protocol import Protocol
from maloti.round4 import KEY
from maloti.schemas import ContractError

LEADS = (1, 2, 3, 4, 5)
LAST_TAUGHT, SCORED = 2020, (2021, 2022, 2023, 2024, 2025, 2026)
MODEL, NOAA, SATELLITE, ECMWF, USUAL = blind.MODEL, blind.NOAA, blind.SATELLITE, "ecmwf_terrain", "usual"
FITTED = {**{n: blind.COLUMNS[n] for n in (MODEL, NOAA, SATELLITE)}, USUAL: ["elevation_m", *practice.SHAPE, *practice.SEASON]}
MUST_BEAT = (USUAL, NOAA, SATELLITE)
RIGHT, CAUGHT = 0.7, 0.5


def plan(proto: Protocol, lead: int) -> Protocol:
    """The protocol with that lead as the main one, which also sets the age of the newest image. Its seal on 2025 and 2026 is lifted: the
    blind test opened them on 29 December 2026."""
    raw = copy.deepcopy(blind.opened(proto).raw)
    raw["forecast"]["lead_days_primary"] = int(lead)
    return Protocol(raw=raw)


def table(sites, modis: dict[str, pd.DataFrame], weather: pd.DataFrame, read: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """One row per site and target day with every input of the blind test's model at this lead. `y` is our own snow record."""
    d = round3.table(sites, modis["labels_terra"], weather, proto, "wide", modis["labels_aqua"])
    d = round5.with_amount(round4.with_reading(d, read, sites, proto), read, weather, sites, proto)
    d = round7.with_more(round6.with_days(d, read, proto), read, d[KEY], sites, proto)
    d = d[[*dict.fromkeys([*KEY, "winter", "y", "elevation_m", *(c for v in FITTED.values() for c in v)])]]
    return d.astype({c: "float32" for c in d.select_dtypes("float64") if c not in ("y", "elevation_m")})


def chances(d: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """Every model fitted on the winters before 2020, for the scored winters."""
    fit, at = d[(d.winter < LAST_TAUGHT) & d.y.notna()], d[d.winter.isin(SCORED)]
    if fit.winter.max() >= min(SCORED):
        raise ContractError("A scored winter must not train a model")
    return at[[*KEY, "winter", "elevation_m", "y"]].assign(**{n: round7.build(n, proto).fit(fit[c], fit.y.astype(int)).predict_proba(at[c])[:, 1] for n, c in FITTED.items()})


def ecmwf_chances(d: pd.DataFrame, y: pd.DataFrame, proto: Protocol) -> pd.DataFrame:
    """ECMWF's main forecast taught the terrain, as in docs/ECMWF_RIVAL_DESIGN.md: each scored winter by a model that learned from every other
    winter held, later ones too, which favours ECMWF."""
    cols, parts = ecmwf_rival.columns("ifs"), []
    d = d.merge(y[[*KEY, "y"]], on=KEY, validate="1:1")
    for w in SCORED:
        fit, at = d[(d.winter != w) & d.y.notna()], d[d.winter == w]
        line = make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=proto["models"]["logistic"]["C"]))
        both = [m.fit(fit[cols], fit.y.astype(int)).predict_proba(at[cols])[:, 1] for m in (round7.build("alike", proto), line)]
        parts.append(at[KEY].assign(**{ECMWF: np.mean(both, axis=0)}))
    return pd.concat(parts, ignore_index=True)


def bare_before(read: pd.DataFrame, sites: pd.DataFrame, max_age: int) -> pd.DataFrame:
    """Was the site bare at the last clear reading that even the five-day outlook could use? The same mornings for every lead."""
    r = round4.looks(read, sites, max(LEADS) + 1, max_age)
    return r[KEY].assign(bare=((r.read_age < max(LEADS) + 1 + max_age) & (r.read_snow < 0.5)).to_numpy())


def judge(p: pd.DataFrame, u: dict) -> dict:
    rivals = [USUAL, NOAA, SATELLITE, ECMWF]
    j = blind.judge(p, rivals, u)
    for r in rivals:
        j["over"][r]["winters_and_days"] = review.compare(p, MODEL, r, u["bootstrap_draws"], u["seed"])
    return j


def can_call(own: dict, sentinel: dict) -> dict:
    """The two conditions, for one lead."""
    clear = all(j["over"][r]["difference_95pct"][0] > 0 for j in (own, sentinel) for r in MUST_BEAT)
    calls = sentinel["calls"][MODEL]
    return {"clearly_better": bool(clear), "calls_hold": bool(calls["right"] >= RIGHT and calls["caught"] >= CAUGHT)}


def horizon(by_lead: dict[int, dict]) -> int:
    """The longest lead that meets both conditions along with every shorter one. 0 if none does."""
    best = 0
    for lead in LEADS:
        if not all(by_lead[lead].values()):
            break
        best = lead
    return best
