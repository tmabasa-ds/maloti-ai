"""The protocol is a file, not code. Its canonical hash goes into the lock, so any edit after freezing is visible."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

MODEL_NAMES = ("seasonal", "raw_calibrated", "weather_only", "weather_site_effects", "terrain_logistic", "terrain_boosting", "persistence",
               "terrain_persistence")
REQUIRED_TOP = ("protocol_version", "endpoint", "forecast", "features", "models", "splits", "comparison", "uncertainty", "spatial", "gates", "persistence",
                "satellite")


class ProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class Stage:
    name: str
    role: str
    train_years: tuple[int, ...]
    test_year: int


@dataclass(frozen=True)
class Protocol:
    raw: dict

    def __getitem__(self, key):
        return self.raw[key]

    @property
    def sha256(self) -> str:
        return hashlib.sha256(json.dumps(self.raw, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    @property
    def version(self) -> str:
        return self.raw["protocol_version"]

    @property
    def development_years(self) -> tuple[int, ...]:
        return tuple(self.raw["splits"]["development_years"])

    @property
    def stages(self) -> list[Stage]:
        return [Stage(s["name"], s["role"], tuple(s["train_years"]), s["test_year"]) for s in self.raw["splits"]["stages"]]

    def stage(self, name: str) -> Stage:
        for s in self.stages:
            if s.name == name:
                return s
        raise ProtocolError(f"Unknown stage {name!r}; protocol defines {[s.name for s in self.stages]}")

    @property
    def primary_stage(self) -> Stage:
        return next(s for s in self.stages if s.role == "primary")

    def feature_group(self, name: str) -> list[str]:
        return list(self.raw["features"][name])

    @property
    def lead_days_primary(self) -> int:
        return int(self.raw["forecast"]["lead_days_primary"])

    @property
    def lead_days_secondary(self) -> tuple[int, ...]:
        return tuple(int(k) for k in self.raw["forecast"]["lead_days_secondary"])

    def image_lag_days(self, lead_days: int) -> int:
        """Days between the newest satellite image the persistence rival may use and the target day.
        The run is issued at 00 UTC on day D minus lead; only images acquired on earlier days count."""
        return int(lead_days) + int(self.raw["persistence"]["image_lag_after_run_day"])

    @property
    def all_features(self) -> list[str]:
        f = self.raw["features"]
        return list(f["weather"]) + list(f["static"]) + list(f["season"])


def validate(raw: dict) -> None:
    missing = [k for k in REQUIRED_TOP if k not in raw]
    if missing:
        raise ProtocolError(f"Protocol missing sections {missing}")
    stages = raw["splits"]["stages"]
    names = [s["name"] for s in stages]
    if len(set(names)) != len(names):
        raise ProtocolError("Duplicate stage names")
    if sum(s["role"] == "primary" for s in stages) != 1:
        raise ProtocolError("Exactly one stage must have role 'primary'")
    dev = set(raw["splits"]["development_years"])
    for s in stages:
        if s["test_year"] in s["train_years"]:
            raise ProtocolError(f"Stage {s['name']}: test year is also a training year")
        if s["test_year"] in dev:
            raise ProtocolError(f"Stage {s['name']}: test year {s['test_year']} is a development year, so it would not be sealed")
        unknown = [y for y in s["train_years"] if y not in dev and y not in {t["test_year"] for t in stages}]
        if unknown:
            raise ProtocolError(f"Stage {s['name']}: training years {unknown} are neither development years nor an earlier stage's test year")
    cmp = raw["comparison"]
    named = [cmp["reference"], cmp["candidate"], *cmp["secondary"], *cmp["controls"], cmp["rival"]]
    bad = [n for n in named if n not in MODEL_NAMES]
    if bad:
        raise ProtocolError(f"Unknown model names in comparison: {bad}")
    if not {"snow_fraction_min", "valid_fraction_min", "season_months"} <= set(raw["endpoint"]):
        raise ProtocolError("Endpoint section incomplete")
    fc = raw["forecast"]
    primary, secondary = fc.get("lead_days_primary"), fc.get("lead_days_secondary")
    if not isinstance(primary, int) or primary < 1 or not isinstance(secondary, list) or not all(isinstance(k, int) and k > primary for k in secondary) \
            or len(set(secondary)) != len(secondary):
        raise ProtocolError("Lead days: one primary lead of at least 1 day, and distinct secondary leads longer than it")
    ep = raw["endpoint"]
    if not 0 < ep.get("ndsi_snow_min", 0) <= 1 or not all(0 < t <= 1 and t != ep["ndsi_snow_min"] for t in ep.get("ndsi_sensitivity", [])):
        raise ProtocolError("Snow label: ndsi_snow_min must be in (0, 1], and sensitivity thresholds must differ from it")
    if raw["persistence"].get("image_lag_after_run_day", -1) < 1 or raw["persistence"].get("max_age_days", 0) < 1:
        raise ProtocolError("Persistence may only use images acquired before the forecast run day, within a positive maximum age")
    for group in ("raw", "weather", "static", "season", "persistence"):
        if group not in raw["features"]:
            raise ProtocolError(f"Feature group {group!r} missing")


def bundled_protocol_path() -> Path:
    """The protocol shipped inside the package. Used by `maloti demo` when no protocol/protocol.json is in the working folder."""
    return Path(str(resources.files("maloti") / "data" / "protocol.json"))


def load_protocol(path: str | Path) -> Protocol:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(raw)
    return Protocol(raw)
