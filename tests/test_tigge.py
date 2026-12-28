"""TIGGE provider (protocol 1.2.0): 6-hourly steps, window summary and conversions."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from maloti.providers import tigge

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("lead,steps", [(1, [0, 6, 12, 18, 24, 30]), (2, [24, 30, 36, 42, 48, 54]), (5, [96, 102, 108, 114, 120, 126])])
def test_window_steps_bracket_the_protocol_window(proto, lead, steps):
    assert tigge.window_steps(proto, lead) == steps


def fields(steps, t_c=-2.0, sf_end=10.0, tp_end=12.0, swe=(5.0, 25.0)):
    f = {"2t": {}, "2d": {}, "10u": {}, "10v": {}, "sd": {}, "sf": {}, "tp": {}, "mn2t6": {}}
    for i, s in enumerate(steps):
        frac = i / (len(steps) - 1)
        f["2t"][s] = 273.15 + t_c
        f["2d"][s] = 273.15 + t_c
        f["10u"][s], f["10v"][s] = 3.0, 4.0
        f["sd"][s] = swe[0] + (swe[1] - swe[0]) * frac
        if s > 0:
            f["sf"][s], f["tp"][s] = sf_end * frac, tp_end * frac
            f["mn2t6"][s] = 273.15 + t_c - 1
    return f


def test_summary_matches_hand_calculation(proto):
    steps = tigge.window_steps(proto, 1)
    row = tigge.summarize(fields(steps), steps, proto)
    t = proto["tigge"]
    assert row["snowfall_cm"] == pytest.approx(10.0 * t["snowfall_cm_per_mm_water"])
    assert row["precip_mm"] == pytest.approx(12.0)
    assert row["depth_end_m"] == pytest.approx(25.0 / t["snow_density_kg_m3"]) and row["depth_start_m"] == pytest.approx(5.0 / t["snow_density_kg_m3"])
    assert row["temp_min_c"] == pytest.approx(-3.0) and row["temp_mean_c"] == pytest.approx(-2.0)
    assert row["positive_degree_hours"] == 0 and row["humidity_mean"] == pytest.approx(100.0)
    assert row["wind_mean"] == pytest.approx(18.0)  # 5 m/s


def test_accumulations_are_differenced_for_longer_leads(proto):
    steps = tigge.window_steps(proto, 2)
    f = fields(steps)
    for name in ("sf", "tp"):
        f[name] = {s: 100.0 + v for s, v in fields(steps, sf_end=10.0, tp_end=10.0)[name].items()}
        f[name][steps[0]] = 100.0
    row = tigge.summarize(f, steps, proto)
    assert row["precip_mm"] == pytest.approx(10.0) and row["snowfall_cm"] == pytest.approx(7.0)


def test_missing_step_is_an_error_not_imputed(proto):
    steps = tigge.window_steps(proto, 1)
    f = fields(steps)
    del f["2t"][12]
    with pytest.raises(ValueError, match="no imputation"):
        tigge.summarize(f, steps, proto)


def test_relative_humidity_is_bounded():
    rh = tigge.relative_humidity(np.array([10.0, 0.0, -10.0]), np.array([0.0, 0.0, -10.0]))
    assert 45 < rh[0] < 55 and rh[1] == pytest.approx(100) and rh[2] == pytest.approx(100)


def test_requests_name_the_control_forecast_and_area(proto):
    import pandas as pd
    sites = pd.DataFrame({"latitude": [-28.8, -30.0], "longitude": [28.4, 29.3]})
    reqs = tigge.requests_for([pd.Timestamp("2019-05-01"), pd.Timestamp("2019-05-31")], tigge.window_steps(proto, 1), sites, 0.25)
    assert all(r["type"] == "cf" and r["origin"] == "ecmf" and r["date"] == "2019-05-01/2019-05-31" for r in reqs)
    assert reqs[0]["step"].startswith("0/") and not reqs[1]["step"].startswith("0/")


def test_protocol_development_seasons_never_include_a_test_season(proto):
    tests = {s.test_year for s in proto.stages}
    assert set(proto.development_years) == set(range(2016, 2025)) and not tests & set(proto.development_years)


@pytest.mark.parametrize("year", [2025, 2026, 2027])
def test_label_script_refuses_sealed_seasons(year, tmp_path):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/data/modis_labels_pc.py"), "--year", str(year), "--out", str(tmp_path / "x.csv")],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "sealed" in (r.stdout + r.stderr)
    assert not (tmp_path / "x.csv").exists()


def test_bundled_protocol_matches(proto):
    assert json.loads((ROOT / "src/maloti/data/protocol.json").read_text(encoding="utf-8")) == proto.raw


class FakeRemote:
    def __init__(self, store, rid):
        self.store, self.request_id = store, rid

    @property
    def status(self):
        return self.store.jobs[self.request_id]["status"]

    @property
    def request(self):
        return self.store.jobs[self.request_id]["request"]

    def download(self, target):
        Path(target).write_bytes(b"GRIB" + self.request_id.encode())

    def get_results(self):
        raise RuntimeError(self.store.jobs[self.request_id]["error"])


class FakeClient:
    """Data Store stand-in: jobs stay queued for `delay` polls; days in `damaged` fail like a damaged tape."""

    def __init__(self, delay=1, damaged=()):
        self.jobs, self.delay, self.damaged, self.submitted = {}, delay, set(damaged), []

    def submit(self, dataset, request):
        rid = f"job{len(self.jobs)}"
        days = tigge._dates(request)
        bad = any(str(d.date()) in self.damaged for d in days)
        self.jobs[rid] = {"request": request, "polls": 0, "status": "accepted", "bad": bad,
                          "error": "MARS AccessError: Requested data is on one or more damaged tape"}
        self.submitted.append(request)
        return FakeRemote(self, rid)

    def get_remote(self, rid):
        j = self.jobs[rid]
        j["polls"] += 1
        if j["polls"] > self.delay:
            j["status"] = "failed" if j["bad"] else "successful"
        return FakeRemote(self, rid)

    def get_jobs(self, limit=None, status=None):
        class J:
            json = {"jobs": [{"jobID": rid} for rid, j in self.jobs.items() if j["status"] != "failed"]}
        return J()


def reqs(n_days=3, start="2017-05-01"):
    import pandas as pd
    days = list(pd.date_range(start, periods=n_days))
    sites = pd.DataFrame({"latitude": [-29.0], "longitude": [28.5]})
    return tigge.requests_for(days, [0, 6, 12, 18, 24, 30], sites, 0.25)


def test_collect_stops_at_deadline_and_resumes_without_resubmitting(tmp_path):
    client = FakeClient(delay=5)
    r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
    assert r["pending"] == 2 and len(client.submitted) == 2
    # A second run (for example after a GitHub timeout) reuses the ledger: nothing new is queued.
    for _ in range(5):
        r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
    assert r["pending"] == 0 and len(r["files"]) == 2 and len(client.submitted) == 2


def test_collect_adopts_a_job_an_earlier_run_left_queued(tmp_path):
    client = FakeClient(delay=0)
    client.submit("tigge-forecasts", reqs()[0])
    r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
    assert r["pending"] == 0 and len(client.submitted) == 2  # one adopted, one new


def test_damaged_tape_is_split_by_day_and_recorded_not_imputed(tmp_path):
    client = FakeClient(delay=0, damaged={"2017-05-02"})
    r = tigge.collect(reqs(), tmp_path, None, max_wait_min=1, poll_s=0, client=client)
    assert r["pending"] == 0 and r["unavailable"] == ["2017-05-02"]
    assert len(r["files"]) == 4  # both parameter groups split; the two good days of each are kept


def test_adoption_reads_every_page_of_existing_jobs(tmp_path):
    client = FakeClient(delay=0)
    first, second = reqs()
    client.submit("tigge-forecasts", first)
    client.submit("tigge-forecasts", second)

    class Page:
        def __init__(self, ids, nxt=None):
            self.json, self.next = {"jobs": [{"jobID": i} for i in ids]}, nxt

    client.get_jobs = lambda limit=None, status=None: Page(["job0"], Page(["job1"]))
    r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
    assert r["pending"] == 0 and len(client.submitted) == 2  # both adopted, the second from page two


def test_local_script_refuses_sealed_seasons_and_needs_a_key(tmp_path, monkeypatch):
    import importlib.util

    import pytest

    spec = importlib.util.spec_from_file_location("tigge_local", Path(__file__).resolve().parents[1] / "scripts" / "data" / "tigge_local.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with pytest.raises(SystemExit, match="sealed"):
        mod.main(["--years", "2025", "--cache", str(tmp_path)])
    monkeypatch.delenv("ECMWF_DATASTORES_KEY", raising=False)
    monkeypatch.setattr(mod, "RC_FILE", tmp_path / "missing")
    assert mod.main(["--years", "2017", "--cache", str(tmp_path), "--out-dir", str(tmp_path)]) == 2


def test_queue_full_rejection_is_resubmitted_not_fatal(tmp_path):
    """ECMWF rejects jobs once the per-user queue is full; that must never count as one of the three strikes."""
    client = FakeClient(delay=0)
    real_get = client.get_remote
    refusals = {"left": 4}

    def get_remote(rid):
        j = client.jobs[rid]
        if refusals["left"] and j["status"] == "accepted":
            refusals["left"] -= 1
            j.update(status="rejected", error="The job has been rejected\nMaximum number queued requests for this dataset has been reached. "
                                              "Please configure your scripts to request data sequentially")
            return FakeRemote(client, rid)
        return real_get(rid)

    client.get_remote = get_remote
    r = None
    for _ in range(6):
        r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
        if not r["pending"]:
            break
    assert r["pending"] == 0 and len(r["files"]) == 2
    ledger = json.loads((tmp_path / "tigge_jobs.json").read_text())
    assert all(not j.get("errors") for j in ledger.values())


def test_network_drop_is_retried_not_a_strike(tmp_path):
    """A home connection that drops (DNS down) must not end the fetch or use up a request's three strikes."""
    client = FakeClient(delay=0)
    real_get = client.get_remote
    drops = {"left": 5}
    dns = ("HTTPSConnectionPool(host='ecds.ecmwf.int', port=443): Max retries exceeded with url: /api/retrieve/v1/jobs/x "
           "(Caused by NameResolutionError(\"Failed to resolve 'ecds.ecmwf.int' ([Errno 11001] getaddrinfo failed)\"))")

    def get_remote(rid):
        if drops["left"]:
            drops["left"] -= 1
            raise ConnectionError(dns)
        return real_get(rid)

    client.get_remote = get_remote
    r = None
    for _ in range(8):
        r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
        if not r["pending"]:
            break
    assert r["pending"] == 0 and len(r["files"]) == 2 and len(client.submitted) == 2  # same jobs, never resubmitted


def test_old_queue_full_and_network_errors_do_not_count_as_strikes():
    job = {"errors": ["The job has been rejected\nMaximum number queued requests for this dataset has been reached"] * 2
           + ["Max retries exceeded with url (Caused by NameResolutionError)"] * 3 + ["MARS error: bad param"]}
    assert tigge._strikes(job) == 1


def test_expired_results_are_resubmitted_and_never_adopted_again(tmp_path):
    """ECMWF deletes finished results after a while; an adopted job whose results are gone must be resubmitted, not crash the run."""
    client = FakeClient(delay=0)
    old = client.submit("tigge-forecasts", reqs()[0])  # an earlier run's job, finished long ago
    client.jobs[old.request_id]["expired"] = True
    real_get = client.get_remote

    def get_remote(rid):
        r = real_get(rid)
        if client.jobs[rid].get("expired"):
            def gone(target):
                raise RuntimeError("404 Client Error: Not Found for url: .../results\\nresults expired")
            r.download = gone
        return r

    client.get_remote = get_remote
    r = None
    for _ in range(4):
        r = tigge.collect(reqs(), tmp_path, None, max_wait_min=0, poll_s=0, client=client)
        if not r["pending"]:
            break
    assert r["pending"] == 0 and len(r["files"]) == 2
    assert len(client.submitted) == 3  # the old job, plus one resubmission and the second request


def test_never_more_than_the_limit_in_the_ecmwf_queue(tmp_path):
    """ECMWF rejects jobs past its small per-user limit, so the fetch must wait for a slot instead of submitting the whole plan."""
    client = FakeClient(delay=1)
    plan = [r for month in ("2017-05-01", "2017-06-01", "2017-07-01") for r in reqs(start=month)]
    most, r = 0, None
    for _ in range(20):
        r = tigge.collect(plan, tmp_path, None, max_wait_min=0, poll_s=0, client=client)
        most = max(most, sum(1 for j in client.jobs.values() if j["status"] == "accepted"))
        if not r["pending"]:
            break
    assert r["pending"] == 0 and len(r["files"]) == 6
    assert len(client.submitted) == 6 and most <= tigge.MAX_IN_FLIGHT
