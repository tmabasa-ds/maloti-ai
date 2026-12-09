"""The protocol is a file, not code. Its canonical hash goes into the lock, so any edit after freezing is visible."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

MODEL_NAMES = ("seasonal", "raw_calibrated", "weather_only", "weather_site_effects", "terrain_logistic", "terrain_boosting")
REQUIRED_TOP = ("protocol_version", "endpoint", "forecast", "features", "models", "splits", "comparison", "uncertainty", "spatial", "gates")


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
    named = [cmp["reference"], cmp["candidate"], *cmp["secondary"], *cmp["controls"]]
    bad = [n for n in named if n not in MODEL_NAMES]
    if bad:
        raise ProtocolError(f"Unknown model names in comparison: {bad}")
    if not {"snow_fraction_min", "valid_fraction_min", "season_months"} <= set(raw["endpoint"]):
        raise ProtocolError("Endpoint section incomplete")
    for group in ("raw", "weather", "static", "season"):
        if group not in raw["features"]:
            raise ProtocolError(f"Feature group {group!r} missing")


def bundled_protocol_path() -> Path:
    """The protocol shipped inside the package. Used by `maloti demo` when no protocol/protocol.json is in the working folder."""
    return Path(str(resources.files("maloti") / "data" / "protocol.json"))


def load_protocol(path: str | Path) -> Protocol:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    validate(raw)
    return Protocol(raw)
