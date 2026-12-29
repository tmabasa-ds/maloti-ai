import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts" / "data"))
import ecmwf_earlier as ee  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from test_tigge import FakeClient  # noqa: E402

from maloti import ai_weather  # noqa: E402
from maloti.providers import gefs, tigge  # noqa: E402


def test_only_2007_to_2015_is_asked_for():
    r = ee.requests()
    assert len(r) == 11 and {d.year for q in r for d in tigge._dates(q)} == set(range(2007, 2016))
    assert all(d.month in range(5, 10) for q in r for d in tigge._dates(q))
    assert r[0]["area"] == "-28.25/27.5/-31.25/29.75"


def test_work_another_job_left_queued_is_collected_and_kept(tmp_path, monkeypatch):
    other = {"date": "2016-05-01/2016-05-02", "param": "1"}
    client = FakeClient()
    done, waiting = "a" * 20, tigge.request_key(other)
    (tmp_path / f"tigge_{done}.grib").write_bytes(b"GRIB")
    rid = client.submit("x", other).request_id
    (tmp_path / "tigge_jobs.json").write_text(json.dumps({done: {"request": {}, "request_id": "old"}, waiting: {"request": other, "request_id": rid}}))
    ours = [{"date": "2007-05-01/2007-05-02", "param": "2"}]
    todo = ee.left_in_queue(tmp_path, ours) + ours
    assert todo == [other, ours[0]]
    assert tigge.collect(todo, tmp_path, None, 1, poll_s=0, client=client)["pending"] == 0
    assert (tmp_path / f"tigge_{done}.grib").exists() and (tmp_path / f"tigge_{waiting}.grib").exists()


def test_a_winter_reads_back_like_the_other_ecmwf_files(tmp_path, monkeypatch):
    shape = len(gefs.LATS), len(gefs.LONS)
    days = pd.date_range("2007-05-01", "2007-05-03")
    got = {(n, r, s): np.full(shape, 280.0 if n == "2t" else s / 2) for n in ("2t", "tp") for r in days for s in gefs.STEPS}
    del got["2t", days[1], 12]
    monkeypatch.setattr(ee, "fields", lambda p: got)
    assert ee.write_winter([Path("x")], days[0], days[-1], tmp_path / "ifs_2007.npz") == ["2007-05-02"]
    f = ai_weather.load(tmp_path / "ifs_2007.npz")
    assert f["precip"].shape == (3, 1, 5, *shape) and np.allclose(f["precip"][0], 3)  # rain in each 6 hours, not since the start
    assert np.isnan(f["temp"][1]).all() and not np.isnan(f["temp"][2]).any()


def test_a_real_grib_message_lands_on_the_kept_grid(tmp_path):
    eccodes = pytest.importorskip("eccodes")
    gid = eccodes.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    values = np.arange(len(gefs.LATS) * len(gefs.LONS), dtype=float) + 200
    for k, v in {"Ni": len(gefs.LONS), "Nj": len(gefs.LATS), "latitudeOfFirstGridPointInDegrees": gefs.LATS[0], "longitudeOfFirstGridPointInDegrees": gefs.LONS[0], "latitudeOfLastGridPointInDegrees": gefs.LATS[-1],
                 "longitudeOfLastGridPointInDegrees": gefs.LONS[-1], "iDirectionIncrementInDegrees": 0.25, "jDirectionIncrementInDegrees": 0.25, "dataDate": 20070501, "bitsPerValue": 16}.items():
        eccodes.codes_set(gid, k, v)
    eccodes.codes_set_values(gid, values)
    with open(tmp_path / "x.grib", "wb") as f:
        eccodes.codes_write(gid, f)
    ((_, run, _), v), = ee.fields(tmp_path / "x.grib").items()
    assert run == pd.Timestamp("2007-05-01") and np.allclose(v.ravel(), values, atol=0.01)


def test_a_winter_ecmwf_refuses_is_asked_for_by_month_then_by_day(tmp_path):
    class Refuses(FakeClient):
        def submit(self, dataset, req):
            if len(tigge._dates(req)) > 31:
                raise RuntimeError("cost limits exceeded, your request is too large")
            return super().submit(dataset, req)

    winter = ee.requests()[0]
    client = Refuses(delay=0, damaged={"2007-06-03"})
    r = tigge.collect([winter], tmp_path, None, 1, poll_s=0, client=client)
    assert r["pending"] == 0 and r["unavailable"] == ["2007-06-03"] and len(r["files"]) == 4 + 29
    jobs = json.loads((tmp_path / "tigge_jobs.json").read_text())
    assert sorted(ee.settled(winter, jobs)) == sorted(r["files"])


def test_requests_of_a_month_are_split_as_before():
    parts = tigge.smaller({"date": "2016-04-30/2016-05-30", "param": "1"})
    assert len(parts) == 31 and parts[0]["date"] == "2016-04-30/2016-04-30"
