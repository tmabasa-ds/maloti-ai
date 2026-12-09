import argparse
import json

import pandas as pd
import pytest

from maloti.providers import openmeteo
from maloti.providers.openmeteo import VARS, summarize

UNITS = {"temperature_2m": "°C", "snowfall": "cm", "snow_depth": "m", "precipitation": "mm", "relative_humidity_2m": "%", "wind_speed_10m": "km/h"}


class FakeResponse:
    def __init__(self, payload, url="https://fixture.invalid/v1/forecast"):
        self._p, self.url, self.status_code = payload, url, 200
        self.content = json.dumps(payload).encode()

    def raise_for_status(self):
        pass

    def json(self):
        return self._p


def record(i, run, units=None, location_id=True):
    times = pd.date_range(run, periods=48, freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    hourly = {"time": times, **{v: [0.5 if v == "snowfall" else 0.1 for _ in times] for v in VARS}}
    r = {"latitude": -29.0 - 0.3 * i, "longitude": 28.5 + 0.3 * i, "elevation": 2500.0 + i, "hourly_units": units or dict(UNITS), "hourly": hourly}
    if location_id:
        r["location_id"] = i
    return r


@pytest.fixture
def env(tmp_path, monkeypatch, proto):
    pd.DataFrame({"site_id": ["A", "B"], "latitude": [-29.0, -29.3], "longitude": [28.5, 28.8], "elevation_m": [2500, 2600], "slope_deg": [5, 6],
                  "aspect_sin": [.1, .2], "aspect_cos": [.9, .8]}).to_csv(tmp_path / "sites.csv", index=False)

    def run(builder, **kw):
        monkeypatch.setattr(openmeteo.requests, "get", lambda url, params=None, timeout=None, headers=None: FakeResponse(builder(params["run"])))
        a = dict(sites_path=tmp_path / "sites.csv", start="2024-06-02", end="2024-06-03", output=tmp_path / "weather.csv", cache=tmp_path / "cache", pause=0.0, limit=None)
        openmeteo.fetch(proto, **{**a, **kw})
    return tmp_path, run


def test_good_path_records_provenance(env):
    tmp, run = env
    run(lambda r: [record(0, r), record(1, r)])
    out = pd.read_csv(tmp / "weather.csv")
    assert len(out) == 4 and set(out.site_id) == {"A", "B"} and out.snowfall_cm.eq(15.0).all() and out.api_elevation_m.notna().all()
    meta = json.loads(next((tmp / "cache").glob("*.meta.json")).read_text())
    assert len(meta["response_sha256"]) == 64 and meta["params"]["models"] == "ecmwf_ifs" and "retrieved_utc" in meta


def test_unit_mismatch_writes_no_final_csv(env):
    tmp, run = env
    bad = dict(UNITS, snowfall="inch")
    with pytest.raises(SystemExit):
        run(lambda r: [record(0, r, bad), record(1, r, bad)])
    assert not (tmp / "weather.csv").exists()


def test_location_order_mismatch_rejected(env):
    tmp, run = env
    with pytest.raises(SystemExit):
        run(lambda r: [record(1, r), record(0, r)])
    assert not (tmp / "weather.csv").exists()


def test_partial_failure_never_writes_final_csv(env):
    tmp, run = env

    def build(r):
        bad = dict(UNITS, snow_depth="cm") if r.startswith("2024-06-02") else None
        return [record(0, r, bad), record(1, r, bad)]

    with pytest.raises(SystemExit):
        run(build)
    assert not (tmp / "weather.csv").exists() and (tmp / "weather.partial.csv").exists()


def test_cached_responses_are_reused(env):
    tmp, run = env
    run(lambda r: [record(0, r), record(1, r)])
    run(lambda r: (_ for _ in ()).throw(AssertionError("network used")), output=tmp / "again.csv")
    pd.testing.assert_frame_equal(pd.read_csv(tmp / "weather.csv"), pd.read_csv(tmp / "again.csv"))


def test_exact_window_sum_and_shifted_window_rejected(proto):
    hours = pd.date_range("2025-06-01T01:00", "2025-06-02T06:00", freq="h")
    payload = {"time": hours.astype(str).tolist(), **{v: [1.0] * len(hours) for v in VARS}}
    assert summarize(payload, "2025-06-02", proto)["snowfall_cm"] == 30
    with pytest.raises(ValueError, match="Missing"):
        summarize({k: v[:-1] for k, v in payload.items()}, "2025-06-02", proto)
    shifted = pd.date_range("2025-06-01T02:00", "2025-06-02T07:00", freq="h")
    with pytest.raises(ValueError, match="Missing"):
        summarize({"time": shifted.astype(str).tolist(), **{v: [1.0] * len(shifted) for v in VARS}}, "2025-06-02", proto)


def test_duplicate_hours_rejected(proto):
    hours = list(pd.date_range("2025-06-01T01:00", "2025-06-02T06:00", freq="h").astype(str)) + ["2025-06-01 05:00:00"]
    with pytest.raises(ValueError, match="Duplicate"):
        summarize({"time": hours, **{v: [1.0] * len(hours) for v in VARS}}, "2025-06-02", proto)


def test_namespace_style_args_not_required():
    assert argparse.Namespace  # fetch takes plain arguments, not a CLI namespace


class StatusResponse(FakeResponse):
    def __init__(self, status):
        super().__init__({})
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise openmeteo.requests.HTTPError(f"{self.status_code}")


def script(monkeypatch, outcomes):
    """Make requests.get return or raise each outcome in turn. Returns the call counter and the recorded sleeps."""
    calls, sleeps = [], []

    def fake_get(url, params=None, timeout=None, headers=None):
        calls.append(headers)
        out = outcomes[len(calls) - 1]
        if isinstance(out, Exception):
            raise out
        return out

    monkeypatch.setattr(openmeteo.requests, "get", fake_get)
    monkeypatch.setattr(openmeteo.time, "sleep", sleeps.append)
    return calls, sleeps


def test_retries_rate_limits_with_backoff_then_succeeds(monkeypatch):
    ok = FakeResponse({"x": 1})
    calls, sleeps = script(monkeypatch, [StatusResponse(429), StatusResponse(503), ok])
    assert openmeteo.get_with_retry({}, backoff=1.0) is ok
    assert len(calls) == 3 and sleeps == [1.0, 2.0]
    assert calls[0]["User-Agent"].startswith("maloti-ai-research/")


def test_retries_dropped_connections_and_gives_up(monkeypatch):
    calls, sleeps = script(monkeypatch, [openmeteo.requests.ConnectionError("down")] * 3)
    with pytest.raises(openmeteo.requests.ConnectionError):
        openmeteo.get_with_retry({}, attempts=3, backoff=1.0)
    assert len(calls) == 3 and len(sleeps) == 2


def test_client_errors_are_not_retried(monkeypatch):
    calls, sleeps = script(monkeypatch, [StatusResponse(404)])
    with pytest.raises(openmeteo.requests.HTTPError):
        openmeteo.get_with_retry({})
    assert len(calls) == 1 and sleeps == []


def test_corrupt_cache_file_is_refetched(env):
    tmp, run = env
    build = lambda r: [record(0, r), record(1, r)]  # noqa: E731
    run(build)
    victim = next(f for f in (tmp / "cache").glob("*.json") if not f.name.endswith(".meta.json"))
    victim.write_text("{ truncated", encoding="utf-8")
    (tmp / "weather.csv").unlink()
    run(build)
    assert len(pd.read_csv(tmp / "weather.csv")) == 4
    assert json.loads(victim.read_text(encoding="utf-8"))
