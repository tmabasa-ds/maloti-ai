"""Archive today's ECMWF IFS 0.25-degree operational run, if it is available."""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from scripts.data.ecmwf_backfill import _load_manifest, _write_output
from scripts.data.ecmwf_common import DEFAULT_BBOX, ECMWFError, RateLimitedSession, configure_log, sha256_file, write_manifest

LOGGER = logging.getLogger(__name__)


def is_complete(output: Path, manifest: dict) -> bool:
    """Return true only when a recorded output hash matches the existing file."""
    if not output.is_file():
        return False
    entry = next((item for item in manifest.get("outputs", []) if item.get("path") == str(output)), None)
    if entry is None or not entry.get("sha256"):
        raise ECMWFError(f"Existing daily output has no matching manifest entry: {output}")
    if sha256_file(output) != entry["sha256"]:
        raise ECMWFError(f"Existing daily output hash differs from manifest: {output}")
    return True


def scheduler_command(root: Path) -> str:
    wrapper = root / "scripts" / "run_ecmwf_daily.ps1"
    task = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{wrapper}"'
    escaped = task.replace('"', '""')
    return f'schtasks.exe /Create /SC DAILY /TN "Maloti ECMWF daily" /TR "{escaped}" /ST 02:30'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-date", help="UTC cycle date in YYYY-MM-DD; defaults to today in UTC")
    parser.add_argument("--bbox", default=",".join(str(value) for value in DEFAULT_BBOX))
    args = parser.parse_args(argv)
    run_date = date.fromisoformat(args.run_date) if args.run_date else datetime.now(UTC).date()
    root = Path(__file__).resolve().parents[2]
    configure_log("ecmwf_daily", root)
    try:
        bbox = tuple(float(value.strip()) for value in args.bbox.split(","))
    except ValueError as exc:
        raise ECMWFError("--bbox must be min_lat,max_lat,min_lon,max_lon") from exc
    if len(bbox) != 4 or bbox[0] >= bbox[1] or bbox[2] >= bbox[3]:
        raise ECMWFError("--bbox must be min_lat,max_lat,min_lon,max_lon in increasing order")

    manifest_path = root / "data" / "manifests" / "ecmwf-open-data-aws.json"
    manifest = _load_manifest(manifest_path)
    output_name = f"ecmwf_oper_box_00z_{run_date:%Y%m%d}.parquet"
    output = root / "data" / "interim" / output_name
    if is_complete(output, manifest):
        LOGGER.info("Already archived: %s", output)
        print(f"ECMWF daily archive already complete: {output}")
    else:
        manifest["status"] = "in_progress"
        manifest["last_attempt_utc"] = datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        write_manifest(manifest_path, manifest)
        cache = root / "data" / "interim" / "cache" / "ecmwf"
        output, rows = _write_output(
            run_date.year,
            [run_date],
            root,
            cache,
            manifest,
            manifest_path,
            bbox,  # type: ignore[arg-type]
            RateLimitedSession(),
            output_name=output_name,
        )
        print(f"ECMWF daily archive complete: {output} ({rows} rows)")
    print("Ensemble and 0.1-degree fields are not archived by this script pending verified current-cycle paths and index access.")
    print("Windows Task Scheduler command (not run):")
    print(scheduler_command(root))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ECMWFError as exc:
        logging.error("Stopped: %s", exc)
        print(f"Stopped: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
