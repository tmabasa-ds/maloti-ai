import json

import numpy as np
import pytest

from scripts.data.ecmwf_common import (
    ECMWFError,
    UnsupportedWindowError,
    deaccumulate_mm,
    kelvin_to_celsius,
    new_manifest,
    operational_file_url,
    parse_index,
    relative_humidity_pct,
    select_step_fields,
    validate_native_window,
    wind_speed_ms,
    write_manifest,
)
from scripts.data.ecmwf_daily import is_complete, scheduler_command


def _index_text(fields: tuple[str, ...] = ("tp", "2t", "2d", "10u", "10v", "sf")) -> str:
    records = []
    for i, name in enumerate(fields):
        records.append({"_offset": i * 100, "_length": 100, "shortName": name, "stepRange": "0-3", "typeOfLevel": "surface"})
    return "\n".join(json.dumps(record) for record in records)


def test_parse_index_and_select_fields():
    records = parse_index(_index_text())
    selected, missing = select_step_fields(records, 3)
    assert tuple(selected) == ("tp", "2t", "2d", "10u", "10v", "sf")
    assert missing == ["sd", "ptype"]
    assert selected["tp"].offset == 0
    assert selected["tp"].length == 100


def test_parse_index_rejects_missing_range_or_unparseable_step():
    with pytest.raises(ECMWFError, match="lacks _offset"):
        parse_index('{"shortName":"tp","stepRange":"0-3"}')
    with pytest.raises(ECMWFError, match="Unrecognized.*step range"):
        parse_index('{"_offset":0,"_length":10,"shortName":"tp","stepRange":"3-hour"}')


def test_select_step_fields_rejects_missing_required_field():
    records = parse_index(_index_text(("tp", "2t", "2d", "10u")))
    with pytest.raises(ECMWFError, match="Required ECMWF field 10v"):
        select_step_fields(records, 3)


def test_deaccumulate_converts_metres_to_interval_millimetres():
    assert deaccumulate_mm({0: 0.0, 3: 0.001, 6: 0.0025}) == {3: 1.0, 6: 1.5}


@pytest.mark.parametrize("values", [{0: 0, 6: 0.001}, {3: 0.001, 6: 0.002}, {0: 0.002, 3: 0.001}])
def test_deaccumulate_rejects_missing_origin_gaps_and_decreases(values):
    with pytest.raises(ECMWFError):
        deaccumulate_mm(values)


def test_temperature_humidity_and_wind_conversions():
    assert kelvin_to_celsius(np.array([273.15, 283.15])).tolist() == pytest.approx([0.0, 10.0])
    assert wind_speed_ms(np.array([3.0]), np.array([4.0])).tolist() == pytest.approx([5.0])
    assert relative_humidity_pct(np.array([20.0]), np.array([10.0])).item() == pytest.approx(52.5, abs=0.2)
    with pytest.raises(ECMWFError, match="different grids"):
        wind_speed_ms(np.array([1.0]), np.array([1.0, 2.0]))


def test_native_window_rule_rejects_unrepresentable_hour_start():
    validate_native_window(3, 30, 3)
    validate_native_window(1, 30, 1)
    with pytest.raises(UnsupportedWindowError, match="no interpolation"):
        validate_native_window(1, 30, 3)


def test_manifest_writer_is_atomic_and_round_trips(tmp_path):
    destination = tmp_path / "data" / "manifests" / "source.json"
    expected = new_manifest("tests")
    write_manifest(destination, expected)
    assert json.loads(destination.read_text(encoding="utf-8")) == expected
    assert not destination.with_suffix(".json.partial").exists()


def test_operational_url_uses_documented_file_pattern():
    assert operational_file_url(__import__("datetime").date(2024, 6, 10), 24).endswith(
        "/20240610/00z/ifs/0p25/oper/20240610000000-24h-oper-fc.grib2"
    )


def test_daily_archive_skips_only_when_manifest_hash_matches(tmp_path):
    output = tmp_path / "run.parquet"
    output.write_bytes(b"fixture")
    manifest = {"outputs": [{"path": str(output), "sha256": "e17c5c3dc8c65f4aabf0c34cf00e7d12a81c9f098fb03d8e8426e432b99f8d6c"}]}
    from scripts.data.ecmwf_common import sha256_file

    manifest["outputs"][0]["sha256"] = sha256_file(output)
    assert is_complete(output, manifest)
    manifest["outputs"][0]["sha256"] = "0" * 64
    with pytest.raises(ECMWFError, match="differs from manifest"):
        is_complete(output, manifest)


def test_daily_scheduler_command_targets_wrapper_without_running_it(tmp_path):
    command = scheduler_command(tmp_path)
    assert "schtasks.exe /Create /SC DAILY" in command
    assert "run_ecmwf_daily.ps1" in command
    assert "/ST 02:30" in command
