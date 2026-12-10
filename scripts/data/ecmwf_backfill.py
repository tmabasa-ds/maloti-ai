"""Backfill ECMWF IFS 0.25-degree operational fields to a cropped Parquet file."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from scripts.data.ecmwf_common import (
    DEFAULT_BBOX,
    OPTIONAL_FIELDS,
    REQUIRED_FIELDS,
    ECMWFError,
    RateLimitedSession,
    configure_log,
    dates_in_season,
    decode_grib_crop,
    new_manifest,
    operational_file_url,
    parse_index,
    select_step_fields,
    sha256_bytes,
    sha256_file,
    utc_now,
    write_manifest,
)

LOGGER = logging.getLogger(__name__)
STEPS = tuple(range(0, 145, 3))


def _cache_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _load_manifest(path: Path) -> dict[str, Any]:
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("source") != "ecmwf-open-data-aws":
            raise ECMWFError(f"Unexpected manifest source in {path}")
        return data
    return new_manifest("scripts/data/ecmwf_backfill.py")


def _manifest_file(manifest: dict[str, Any], identity: str, entry: dict[str, Any]) -> None:
    files = manifest["files"]
    for index, existing in enumerate(files):
        if existing.get("identity") == identity:
            files[index] = entry
            return
    entry["identity"] = identity
    files.append(entry)


def _record_missing_optional(manifest: dict[str, Any], run_date: date, step: int, name: str) -> None:
    identity = f"{run_date.isoformat()}|{step}|{name}"
    missing = manifest["missing_optional"]
    if not any(f"{item['date']}|{item['step']}|{item['field']}" == identity for item in missing):
        missing.append({"date": run_date.isoformat(), "step": step, "field": name})


def _fetch_index(url: str, cache_dir: Path, client: RateLimitedSession, manifest: dict[str, Any], manifest_path: Path) -> list:
    index_url = f"{url}.index"
    cache_path = cache_dir / "indexes" / f"{_cache_key(index_url)}.index"
    sidecar = cache_path.with_suffix(".json")
    if cache_path.exists() and sidecar.exists():
        metadata = json.loads(sidecar.read_text(encoding="utf-8"))
        body = cache_path.read_bytes()
        text = body.decode("utf-8")
        digest = sha256_bytes(body)
        if digest != metadata.get("sha256"):
            raise ECMWFError(f"Cached index hash mismatch: {cache_path}")
        item = {**metadata, "retrieved_utc": metadata["retrieved_utc"], "cached": True}
    else:
        response = client.get(index_url)
        body = response.content
        response.close()
        text = body.decode("utf-8")
        digest = sha256_bytes(body)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = cache_path.with_suffix(".partial")
        temporary.write_bytes(body)
        temporary.replace(cache_path)
        item = {
            "path": str(cache_path),
            "url": index_url,
            "retrieved_utc": utc_now(),
            "bytes": len(body),
            "sha256": digest,
            "licence": "CC BY 4.0 + ECMWF Terms of Use",
            "command": "python -m scripts.data.ecmwf_backfill",
        }
        sidecar.write_text(json.dumps(item, sort_keys=True) + "\n", encoding="utf-8")
    _manifest_file(manifest, f"index:{index_url}", item)
    write_manifest(manifest_path, manifest)
    return parse_index(text)


def _fetch_field(
    base_url: str,
    field: str,
    index_record: Any,
    cache_dir: Path,
    client: RateLimitedSession,
    manifest: dict[str, Any],
    manifest_path: Path,
    bbox: tuple[float, float, float, float],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, str]:
    range_end = index_record.offset + index_record.length - 1
    identity = f"{base_url}|{index_record.offset}-{range_end}"
    key = _cache_key(identity)
    crop_path = cache_dir / "crops" / f"{key}.npz"
    sidecar = crop_path.with_suffix(".json")
    if crop_path.exists() and sidecar.exists():
        metadata = json.loads(sidecar.read_text(encoding="utf-8"))
        if metadata.get("identity") != identity or metadata.get("crop_sha256") != sha256_file(crop_path):
            raise ECMWFError(f"Cached crop or metadata hash mismatch: {crop_path}")
        with np.load(crop_path, allow_pickle=False) as values:
            return values["lat"], values["lon"], values["value"], str(values["units"].item())

    response = client.get(base_url, (index_record.offset, range_end))
    raw = response.content
    response.close()
    if len(raw) != index_record.length:
        raise ECMWFError(f"Range returned {len(raw)} bytes, index declares {index_record.length}")
    raw_sha = sha256_bytes(raw)
    lat, lon, values, units = decode_grib_crop(raw, bbox)
    del raw
    crop_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = crop_path.with_suffix(".partial.npz")
    np.savez_compressed(temporary, lat=lat, lon=lon, value=values, units=np.asarray(units))
    temporary.replace(crop_path)
    item = {
        "path": str(crop_path),
        "url": base_url,
        "byte_range": f"{index_record.offset}-{range_end}",
        "retrieved_utc": utc_now(),
        "bytes": index_record.length,
        "sha256": raw_sha,
        "crop_sha256": sha256_file(crop_path),
        "licence": "CC BY 4.0 + ECMWF Terms of Use",
        "command": "python -m scripts.data.ecmwf_backfill",
        "identity": identity,
        "field": field,
    }
    sidecar.write_text(json.dumps(item, sort_keys=True) + "\n", encoding="utf-8")
    _manifest_file(manifest, f"range:{identity}", item)
    write_manifest(manifest_path, manifest)
    return lat, lon, values, units


def _write_output(
    year: int,
    dates: list[date],
    root: Path,
    cache_dir: Path,
    manifest: dict[str, Any],
    manifest_path: Path,
    bbox: tuple[float, float, float, float],
    client: RateLimitedSession,
    output_name: str | None = None,
) -> tuple[Path, int]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise ECMWFError("Install the optional data dependencies with: pip install -e .[data]") from exc

    output_dir = root / "data" / "interim"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / (output_name or f"ecmwf_oper_box_{year}.parquet")
    partial = output.with_suffix(".partial.parquet")
    if partial.exists():
        partial.unlink()
    schema = pa.schema([
        ("run_utc", pa.timestamp("us", tz="UTC")),
        ("valid_time_utc", pa.timestamp("us", tz="UTC")),
        ("step_hours", pa.int16()),
        ("latitude", pa.float32()),
        ("longitude", pa.float32()),
        ("field", pa.string()),
        ("value", pa.float64()),
        ("units", pa.string()),
    ])
    writer = pq.ParquetWriter(partial, schema, compression="zstd")
    row_count = 0
    index_dir = root / "data" / "raw" / "ecmwf"
    try:
        for run_date in dates:
            run_utc = datetime(run_date.year, run_date.month, run_date.day, tzinfo=UTC)
            for step in STEPS:
                url = operational_file_url(run_date, step)
                records = _fetch_index(url, index_dir, client, manifest, manifest_path)
                selected, missing_optional = select_step_fields(records, step)
                for name in missing_optional:
                    _record_missing_optional(manifest, run_date, step, name)
                for field in (*REQUIRED_FIELDS, *OPTIONAL_FIELDS):
                    record = selected.get(field)
                    if record is None:
                        continue
                    lat, lon, values, units = _fetch_field(url, field, record, cache_dir, client, manifest, manifest_path, bbox)
                    valid_time = run_utc + timedelta(hours=step)
                    count = values.size
                    table = pa.table({
                        "run_utc": pa.array([run_utc] * count, type=pa.timestamp("us", tz="UTC")),
                        "valid_time_utc": pa.array([valid_time] * count, type=pa.timestamp("us", tz="UTC")),
                        "step_hours": pa.array(np.full(count, step, dtype=np.int16)),
                        "latitude": pa.array(lat.astype(np.float32)),
                        "longitude": pa.array(lon.astype(np.float32)),
                        "field": pa.array([field] * count),
                        "value": pa.array(values.astype(np.float64)),
                        "units": pa.array([units] * count),
                    }, schema=schema)
                    writer.write_table(table)
                    row_count += count
                write_manifest(manifest_path, manifest)
                LOGGER.info("run=%s step=%s fields=%s rows=%s", run_date, step, len(selected), row_count)
    finally:
        writer.close()
    if row_count == 0:
        raise ECMWFError("No ECMWF rows were written")
    partial.replace(output)
    digest = sha256_file(output)
    manifest["outputs"] = [item for item in manifest["outputs"] if item.get("path") != str(output)]
    manifest["outputs"].append({"path": str(output), "sha256": digest, "rows": row_count, "created_utc": utc_now()})
    manifest["status"] = "grid_archive_complete_site_summary_blocked_by_window"
    write_manifest(manifest_path, manifest)
    return output, row_count


def _parse_bbox(text: str) -> tuple[float, float, float, float]:
    try:
        values = tuple(float(value.strip()) for value in text.split(","))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("bbox must be min_lat,max_lat,min_lon,max_lon") from exc
    if len(values) != 4 or not (values[0] < values[1] and values[2] < values[3]):
        raise argparse.ArgumentTypeError("bbox must be min_lat,max_lat,min_lon,max_lon in increasing order")
    return values


def _dates(args: argparse.Namespace) -> list[date]:
    if args.start_date or args.end_date:
        if not args.start_date or not args.end_date:
            raise ECMWFError("--start-date and --end-date must be supplied together")
        start = date.fromisoformat(args.start_date)
        end = date.fromisoformat(args.end_date)
        if start > end or start.year != args.year or end.year != args.year:
            raise ECMWFError("Date range must be ordered and within --year")
        return [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return dates_in_season(args.year)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, required=True, choices=range(2023, 2027))
    parser.add_argument("--start-date")
    parser.add_argument("--end-date")
    parser.add_argument("--bbox", type=_parse_bbox, default=DEFAULT_BBOX)
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    configure_log("ecmwf_backfill", root)
    if args.year == 2023 and _dates(args)[0] < date(2023, 1, 18):
        raise ECMWFError("ECMWF open data begins on 2023-01-18")
    manifest_path = root / "data" / "manifests" / "ecmwf-open-data-aws.json"
    manifest = _load_manifest(manifest_path)
    manifest["status"] = "in_progress"
    manifest["last_attempt_utc"] = utc_now()
    write_manifest(manifest_path, manifest)
    cache_dir = root / "data" / "interim" / "cache" / "ecmwf"
    client = RateLimitedSession()
    output, rows = _write_output(args.year, _dates(args), root, cache_dir, manifest, manifest_path, args.bbox, client)
    print(f"ECMWF grid backfill complete: {output} ({rows} rows; {len(manifest['files'])} source entries)")
    print("No site weather CSV was written: the protocol starts at run +1 h, while these fields are 3-hourly; interpolation is not permitted.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ECMWFError as exc:
        logging.error("Stopped: %s", exc)
        print(f"Stopped: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
