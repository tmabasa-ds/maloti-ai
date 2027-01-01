"""The record of what people are told: docs/TOLD_2027_DESIGN.md."""
import datetime as dt
import gzip
import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("told_record", Path(__file__).parents[1] / "scripts" / "told" / "record.py")
told = importlib.util.module_from_spec(spec)
spec.loader.exec_module(told)

NOW = dt.datetime(2027, 5, 3, 14, 20, tzinfo=dt.UTC)
OURS, OTHER = "http://www.weathersa.co.za/Documents/Warnings/KZN_CAP_Snow_1.xml", "http://elsewhere.example/x.xml"


def feed(*urls):
    return ("<rss><channel>" + "".join(f"<item><link>{u}</link></item>" for u in urls) + "</channel></rss>").encode()


def answer():
    hour = lambda k: {"time": (NOW.replace(minute=0) + dt.timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M:%SZ"), "data": {  # noqa: E731
        "instant": {"details": {"air_temperature": -1.5, "wind_speed": 9}},
        "next_6_hours": {"summary": {"symbol_code": "lightsnow"}, "details": {"precipitation_amount": 1.2, "probability_of_precipitation": 60}}}}
    return json.dumps({"properties": {"meta": {"updated_at": "2027-05-03T13:00:00Z"}, "timeseries": [hour(k) for k in range(0, 120, 6)]}}).encode()


def web(url, client=None):
    if url.startswith(told.YR):
        assert client == "test app"
        return answer()
    if url == told.FEEDS["south-africa"][0]:
        return feed(OURS, OURS, OTHER)
    if url == told.FEEDS["lesotho"][0]:
        return feed()
    assert url == OURS, "only the service's own addresses may be opened"
    return b"<alert/>"


def test_keeps_what_was_published(tmp_path):
    assert told.record(tmp_path, NOW, "test app", web)
    y = json.loads(gzip.decompress((tmp_path / "yr" / "2027-05-03.json.gz").read_bytes()))
    assert len(y["sites"]) == 97 and "CC BY 4.0" in y["credit"]
    hours = y["sites"]["M01"]["hours"]
    assert hours[0] == {"time": "2027-05-03T14:00:00Z", "temp_c": -1.5, "h6": ["lightsnow", 1.2, 60]}
    assert hours[-1]["time"] <= "2027-05-06T20:20:00Z"
    assert [f.read_bytes() for f in (tmp_path / "warnings" / "south-africa" / "cap").iterdir()] == [b"<alert/>"]


def test_a_second_run_changes_no_forecast(tmp_path):
    told.record(tmp_path, NOW, "test app", web)
    f = tmp_path / "yr" / "2027-05-03.json.gz"
    before = f.read_bytes()
    told.record(tmp_path, NOW + dt.timedelta(hours=2), "test app", web)
    assert f.read_bytes() == before and len((tmp_path / "log.jsonl").read_text().splitlines()) == 2


def test_one_source_failing_keeps_the_others(tmp_path):
    def broken(url, client=None):
        if url == told.FEEDS["south-africa"][0]:
            raise OSError("down")
        return web(url, client)
    assert not told.record(tmp_path, NOW, "test app", broken)
    assert (tmp_path / "yr" / "2027-05-03.json.gz").exists()
    assert "FAILED" in json.loads((tmp_path / "log.jsonl").read_text())["south-africa"]


@pytest.mark.parametrize(("client", "now"), [("", NOW), ("test app", NOW.replace(hour=9))])
def test_yr_is_not_asked_without_a_name_or_too_early(tmp_path, client, now):
    def no_yr(url, c=None):
        assert not url.startswith(told.YR)
        return web(url, c)
    assert told.record(tmp_path, now, client, no_yr)
    assert not (tmp_path / "yr").exists()
