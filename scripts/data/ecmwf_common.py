"""Shared, resumable helpers for ECMWF Open Data downloads."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import numpy as np
import requests

BUCKET = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"
LICENCE = "CC BY 4.0 + ECMWF Terms of Use"
ATTRIBUTION = "Contains ECMWF open data, CC BY 4.0"
RETRY_STATUSES = {429, 500, 502, 503, 504}
REQUIRED_FIELDS = ("tp", "2t", "2d", "10u", "10v")
OPTIONAL_FIELDS = ("sf", "sd", "ptype")
DEFAULT_BBOX = (-30.25, -28.5, 28.0, 29.75)


class ECMWFError(RuntimeError):
    """A download, parsing, decoding, or data-contract error."""


class UnsupportedWindowError(ECMWFError):
    """The requested time window cannot be represented by native steps."""


@dataclass(frozen=True)
class IndexRecord:
    raw: dict[str, Any]
    offset: int
    length: int
    short_name: str
    step_start: int
    step_end: int


def parse_index(text: str) -> list[IndexRecord]:
    """Parse the JSON-lines index and require a byte range for every message."""
    if not text.strip():
        raise ECMWFError("ECMWF index is empty")
    try:
        decoded: Any
        try:
            decoded = json.loads(text)
            rows = decoded if isinstance(decoded, list) else [decoded]
        except json.JSONDecodeError:
            rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    except json.JSONDecodeError as exc:
        raise ECMWFError(f"Invalid JSON in ECMWF index: {exc}") from exc

    result: list[IndexRecord] = []
    for row in rows:
        if not isinstance(row, dict):
            raise ECMWFError("ECMWF index entry is not a JSON object")
        try:
            offset = int(row["_offset"])
            length = int(row["_length"])
            short_name = str(row["shortName"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ECMWFError("ECMWF index entry lacks _offset, _length, or shortName") from exc
        step_range = str(row.get("stepRange", row.get("step", "")))
        match = re.fullmatch(r"(\d+)(?:-(\d+))?", step_range)
        if match is None:
            raise ECMWFError(f"Unrecognized ECMWF step range: {step_range!r}")
        first = int(match.group(1))
        last = int(match.group(2) or match.group(1))
        if offset < 0 or length <= 0 or last < first:
            raise ECMWFError("ECMWF index contains an invalid byte range or step")
        result.append(IndexRecord(row, offset, length, short_name, first, last))
    if not result:
        raise ECMWFError("ECMWF index has no records")
    return result


def select_step_fields(records: list[IndexRecord], step: int) -> tuple[dict[str, IndexRecord], list[str]]:
    """Return required and available optional surface fields for one step."""
    selected: dict[str, IndexRecord] = {}
    missing: list[str] = []
    for name in (*REQUIRED_FIELDS, *OPTIONAL_FIELDS):
        matches = [record for record in records if record.short_name == name and record.step_end == step]
        surface = [r for r in matches if str(r.raw.get("typeOfLevel", "")).lower() in {"surface", "heightaboveground"}]
        matches = surface or matches
        if len(matches) > 1:
            raise ECMWFError(f"Multiple {name} fields found at step {step}")
        if matches:
            selected[name] = matches[0]
        elif name in REQUIRED_FIELDS:
            raise ECMWFError(f"Required ECMWF field {name} missing at step {step}")
        else:
            missing.append(name)
    return selected, missing


def operational_file_url(run_date: date, step: int) -> str:
    stamp = run_date.strftime("%Y%m%d")
    return f"{BUCKET}/{stamp}/00z/ifs/0p25/oper/{stamp}000000-{step}h-oper-fc.grib2"


def validate_native_window(start_hours: float, end_hours: float, native_step_hours: int) -> None:
    """Reject windows whose endpoints are not represented by native samples."""
    if native_step_hours <= 0 or end_hours <= start_hours:
        raise ECMWFError("Invalid window or native step")
    for endpoint in (start_hours, end_hours):
        if not math.isclose(endpoint / native_step_hours, round(endpoint / native_step_hours), abs_tol=1e-9):
            raise UnsupportedWindowError(
                f"Window endpoint {endpoint:g} h is not on the native {native_step_hours} h grid; no interpolation is allowed"
            )


def deaccumulate_mm(cumulative_metres: dict[int, float]) -> dict[int, float]:
    """Convert cumulative water-equivalent metres to interval millimetres."""
    if not cumulative_metres or 0 not in cumulative_metres:
        raise ECMWFError("Accumulation series must include step 0")
    steps = sorted(cumulative_metres)
    if steps[0] != 0 or any(b - a != 3 for a, b in zip(steps, steps[1:], strict=False)):
        raise ECMWFError("Accumulation series has a missing or non-3-hour step")
    values = [float(cumulative_metres[step]) for step in steps]
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ECMWFError("Accumulation contains a missing or negative value")
    if any(b + 1e-9 < a for a, b in zip(values, values[1:], strict=False)):
        raise ECMWFError("Cumulative accumulation decreased")
    return {step: (values[i] - values[i - 1]) * 1000 for i, step in enumerate(steps) if i > 0}


def kelvin_to_celsius(values: np.ndarray) -> np.ndarray:
    result = np.asarray(values, dtype=float) - 273.15
    if not np.isfinite(result).all():
        raise ECMWFError("Temperature field contains missing values")
    return result


def wind_speed_ms(u10: np.ndarray, v10: np.ndarray) -> np.ndarray:
    u = np.asarray(u10, dtype=float)
    v = np.asarray(v10, dtype=float)
    if u.shape != v.shape or not np.isfinite(u).all() or not np.isfinite(v).all():
        raise ECMWFError("Wind fields are incomplete or have different grids")
    return np.hypot(u, v)


def relative_humidity_pct(temp_c: np.ndarray, dewpoint_c: np.ndarray) -> np.ndarray:
    temp = np.asarray(temp_c, dtype=float)
    dew = np.asarray(dewpoint_c, dtype=float)
    if temp.shape != dew.shape or not np.isfinite(temp).all() or not np.isfinite(dew).all():
        raise ECMWFError("Temperature and dewpoint grids are incomplete or differ")
    rh = 100 * np.exp((17.625 * dew / (243.04 + dew)) - (17.625 * temp / (243.04 + temp)))
    if not np.isfinite(rh).all() or (rh < 0).any() or (rh > 100.01).any():
        raise ECMWFError("Relative humidity calculation is outside 0 to 100 percent")
    return np.clip(rh, 0, 100)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def new_manifest(tool: str) -> dict[str, Any]:
    return {
        "source": "ecmwf-open-data-aws",
        "licence": LICENCE,
        "commercial_use": "yes",
        "attribution": ATTRIBUTION,
        "created_utc": utc_now(),
        "tool": tool,
        "files": [],
        "outputs": [],
        "missing_optional": [],
        "status": "not_started",
    }


class RateLimitedSession:
    """One-connection HTTP client with host spacing and bounded retries."""

    def __init__(self, minimum_interval: float = 1.0, attempts: int = 4, session: requests.Session | None = None):
        self.minimum_interval = minimum_interval
        self.attempts = attempts
        self.session = session or requests.Session()
        self.last_request: dict[str, float] = {}

    def get(self, url: str, byte_range: tuple[int, int] | None = None) -> requests.Response:
        host = urlparse(url).netloc
        for attempt in range(self.attempts):
            wait = self.minimum_interval - (time.monotonic() - self.last_request.get(host, 0.0))
            if wait > 0:
                time.sleep(wait)
            headers = {"Accept-Encoding": "identity"}
            if byte_range is not None:
                headers["Range"] = f"bytes={byte_range[0]}-{byte_range[1]}"
            response = self.session.get(url, headers=headers, timeout=(30, 180), stream=False)
            self.last_request[host] = time.monotonic()
            if response.status_code in RETRY_STATUSES and attempt + 1 < self.attempts:
                response.close()
                time.sleep(5 * (2**attempt))
                continue
            if byte_range is None:
                response.raise_for_status()
            else:
                if response.status_code != 206:
                    raise ECMWFError(f"Range request returned HTTP {response.status_code}, expected 206")
                content_range = response.headers.get("Content-Range", "")
                expected = f"bytes {byte_range[0]}-{byte_range[1]}/"
                if not content_range.startswith(expected):
                    raise ECMWFError("Range response Content-Range does not match the requested bytes")
            return response
        raise ECMWFError("Retry loop ended unexpectedly")


def decode_grib_crop(data: bytes, bbox: tuple[float, float, float, float]) -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    """Decode one field, retain only bbox values, and discard the global field."""
    try:
        import eccodes
    except ImportError as exc:
        raise ECMWFError("Install the optional data dependencies with: pip install -e .[data]") from exc
    min_lat, max_lat, min_lon, max_lon = bbox
    with tempfile.NamedTemporaryFile(suffix=".grib2") as temporary:
        temporary.write(data)
        temporary.flush()
        with Path(temporary.name).open("rb") as stream:
            gid = eccodes.codes_grib_new_from_file(stream)
            if gid is None:
                raise ECMWFError("Range response did not contain a decodable GRIB message")
            try:
                lat = np.asarray(eccodes.codes_get_array(gid, "latitudes"), dtype=float)
                lon = np.asarray(eccodes.codes_get_array(gid, "longitudes"), dtype=float)
                values = np.asarray(eccodes.codes_get_array(gid, "values"), dtype=float)
                units = str(eccodes.codes_get(gid, "units"))
                missing = float(eccodes.codes_get(gid, "missingValue"))
                if not (lat.size == lon.size == values.size):
                    raise ECMWFError("GRIB coordinate and value arrays have different lengths")
                mask = (lat >= min_lat) & (lat <= max_lat) & (lon >= min_lon) & (lon <= max_lon)
                if not mask.any():
                    raise ECMWFError("GRIB field has no grid points in the requested bounding box")
                crop_values = values[mask]
                if not np.isfinite(crop_values).all() or np.isclose(crop_values, missing).any():
                    raise ECMWFError("GRIB crop contains missing values")
                return lat[mask], lon[mask], crop_values, units
            finally:
                eccodes.codes_release(gid)


def configure_log(script_name: str, root: Path) -> Path:
    log_dir = root / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = log_dir / f"{script_name}_{stamp}.log"
    logging.basicConfig(level=logging.INFO, format="%(asctime)sZ %(levelname)s %(message)s", handlers=[logging.FileHandler(path, encoding="utf-8"), logging.StreamHandler()])
    return path


def dates_in_season(year: int) -> list[date]:
    start = date(year, 5, 1)
    end = date(year, 9, 30)
    count = (end - start).days + 1
    return [start + timedelta(days=i) for i in range(count)]
