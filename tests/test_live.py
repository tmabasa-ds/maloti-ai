"""The live run: what it may touch, the deadline, the published file, and the scoring."""
import base64
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from maloti import live, snowfall, snowfall3
from maloti.protocol import load_protocol
from maloti.schemas import ContractError

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / "live"), str(ROOT / "scripts" / "data")]
PROTO = load_protocol(ROOT / "protocol" / "protocol.json")


def test_test_winters_are_out_of_reach():
    for day in ("2025-07-01", "2026-05-01", "2026-09-30", "2026-12-14", "2027-10-01"):
        with pytest.raises(ContractError):
            live.check_day(pd.Timestamp(day))
    assert live.kind(live.check_day(pd.Timestamp("2027-04-30"))) == "rehearsal"
    assert live.kind(live.check_day(pd.Timestamp("2027-05-01"))) == "live"


def test_history_starts_as_in_training_and_never_before_the_first_day():
    assert live.first_run(pd.Timestamp("2027-07-10")) == pd.Timestamp("2027-04-30")
    assert live.first_run(pd.Timestamp("2027-02-01")) == pd.Timestamp("2026-12-31")
    assert live.first_run(pd.Timestamp("2026-12-30")) == live.FIRST_DAY


def published(days: int = 3, sites: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    q = pd.DataFrame([{"site_id": f"s{i}", "date": pd.Timestamp("2027-06-01") + pd.Timedelta(days=d)} for d in range(days) for i in range(sites)])
    for c in (*(f"cover_{m}" for m in live.COVER), *(f"fellpart_{p}" for p in live.PART_READS), *(f"amount_{s}" for s in live.SOURCES), *(f"melt_{s}" for s in live.SOURCES)):
        q[c] = rng.uniform(0, 1, len(q)).round(4)
    for n, ps in live.FELL.items():
        q[f"fell_{n}"] = live.parts_mean({p: q[f"fellpart_{p}"] for p in ps}, ps)
    return q


def test_a_published_file_gives_back_what_was_said(tmp_path):
    q, files = published(), []
    for day, g in q.groupby("date"):
        files.append(tmp_path / f"{day:%Y-%m-%d}.json")
        files[-1].write_text(json.dumps(live.to_json(g, {"for": f"{day:%Y-%m-%d}"})))
    back = live.from_json(files)
    assert np.allclose(back.cover_maloti, q.cover_maloti) and np.allclose(back.part_taught, q.fellpart_taught) and np.allclose(back.melt_ecmwf_ens, q.melt_ecmwf_ens)


def test_a_window_with_a_missing_day_is_not_scored():
    d = published(4).rename(columns=lambda c: c.replace("fellpart_", "part_"))
    looks = pd.DataFrame({"site_id": "s0", "date": pd.to_datetime(["2027-06-01", "2027-06-04"]), "amount": [0.0, 0.8], "snow": [False, True]})
    w, second = snowfall.windows(looks, 10), {p: [2.0, 0, 0, 0] for p in live.PART_READS}
    p = live.snowfall_windows(w, d, second)
    fell = d[(d.site_id == "s0") & (d.date > "2027-06-01")]
    lasted = 1 / (1 + np.exp(-2))
    assert len(p) == 1 and p.y.iloc[0] == 1
    assert p.noaa.iloc[0] == pytest.approx(1 - np.prod(1 - fell.part_noaa * lasted))
    assert live.snowfall_windows(w, d[d.date != "2027-06-03"], second).empty


def test_too_little_snow_cannot_decide_and_a_win_needs_both_judges():
    rng = np.random.default_rng(1)
    days = pd.date_range("2027-05-01", periods=100)
    p = pd.DataFrame({"date": np.repeat(days, 20)})
    p["y"] = (rng.random(len(p)) < np.repeat(rng.random(100) < 0.3, 20) * 0.9).astype(int)
    p = p.assign(winter=2027, maloti=np.clip(p.y * 0.8 + 0.05, 0, 1), **{m: 0.27 for m in live.COVER if m != "maloti"})
    good = live.judge(p, live.COVER, live.ECMWF_COVER, PROTO, 10)
    assert good["enough"] and good["clear_over_ecmwf"] and live.verdict(good, good) == "win"
    assert live.verdict(good, {"clear_over_ecmwf": False}) == "no win shown"
    few = live.judge(p[p.date < days[8]], live.COVER, live.ECMWF_COVER, PROTO, 10)
    assert live.verdict(few, good) == "cannot decide"


def test_model_file_must_be_the_one_on_record(tmp_path):
    t = live.Taught((), [], {}, {}, PROTO)
    live.save(t, tmp_path, {"winters_to": 2024})
    assert live.load(tmp_path)[1]["winters_to"] == 2024
    with open(tmp_path / "model.pkl.xz", "ab") as f:
        f.write(b"x")
    with pytest.raises(ContractError):
        live.load(tmp_path)


def test_log_time_comes_from_the_proof_and_the_proof_must_fit(tmp_path):
    logged = pytest.importorskip("logged")
    (tmp_path / "outlooks").mkdir()
    (tmp_path / "outlooks" / "2027-06-02.json").write_text("{}")
    digest = live.sha256(tmp_path / "outlooks" / "2027-06-02.json")

    def bundle(sha, when):
        said = base64.b64encode(json.dumps({"subject": [{"digest": {"sha256": sha}}]}).encode()).decode()
        (tmp_path / "b.json").write_text(json.dumps({"dsseEnvelope": {"payload": said}, "verificationMaterial": {"tlogEntries": [{"integratedTime": str(int(pd.Timestamp(when, tz="UTC").timestamp()))}]}}))
    args = ["--store", str(tmp_path), "--day", "2027-06-02", "--bundle", str(tmp_path / "b.json"), "--url", "u"]
    bundle(digest, "2027-06-01 20:01")
    logged.main(args)
    assert json.loads((tmp_path / "attested.json").read_text())["2027-06-02"]["in_time"] is False
    bundle(digest, "2027-06-01 14:20")
    logged.main(args)
    assert json.loads((tmp_path / "attested.json").read_text())["2027-06-02"]["in_time"] is True
    bundle("0" * 64, "2027-06-01 14:20")
    with pytest.raises(SystemExit):
        logged.main(args)


def test_unknown_unit_from_ecmwf_stops_the_run():
    from maloti.providers import ai_weather

    assert ai_weather.UNITS["m"] == 1000 and ai_weather.UNITS["kg m**-2"] == 1 and "cm" not in ai_weather.UNITS


def test_the_site_shows_the_replay_on_record():
    root = Path(__file__).resolve().parents[1]
    assert (root / "web/data/live_replay.json").read_bytes() == (root / "data/practice/live_replay.json").read_bytes()


def with_version3(q: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    q = q.assign(fell_version2=q.fell_maloti, **{f"fellpart_{p}": rng.uniform(0, 1, len(q)).round(4) for p in live.PARTS3}, **{f"stay_{p}": rng.normal(0, 1, len(q)).round(4) for p in live.PARTS3})
    return q.assign(**{f"fell_{n}": snowfall3.odds_mean([q[f"fellpart_{p}"] for p in ps]) for n, ps in live.FELL3.items()})


def test_version3_windows_come_from_the_file_and_version2_stands_in_where_it_is_missing(tmp_path):
    q, files = published(4), []
    new = with_version3(q)
    for day, g in q.groupby("date"):  # the second day has no upper air
        files.append(tmp_path / f"{day:%Y-%m-%d}.json")
        files[-1].write_text(json.dumps(live.to_json(g if day.day == 2 else new.loc[g.index], {"for": f"{day:%Y-%m-%d}"})))
    d = live.from_json(files)
    looks = pd.DataFrame({"site_id": "s0", "date": pd.to_datetime(["2027-06-01", "2027-06-04"]), "amount": [0.0, 0.8], "snow": [False, True]})
    w, second, second3 = snowfall.windows(looks, 10), {p: [2.0, 0, 0, 0] for p in live.PART_READS}, {p: [1.0, 0, 0, 0] for p in live.PARTS3}
    p = live.snowfall_windows(w, d, second, second3).iloc[0]
    x, old = d[(d.site_id == "s0") & (d.date > "2027-06-01")], 1 / (1 + np.exp(-2))
    curve = lambda z: 1 / (1 + np.exp(-z))  # noqa: E731
    daily = [r.fell_maloti * (old if r.date.day == 2 else (curve(1 + r.stay_noaa3) + curve(1 + r.stay_ecmwf3)) / 2) for r in x.itertuples()]
    assert p.maloti == pytest.approx(1 - np.prod(1 - np.array(daily)), abs=2e-4)
    assert p.version2 == pytest.approx(live.snowfall_windows(w, d, second).maloti.iloc[0]) and p.version2 != pytest.approx(p.maloti)
    assert set(live.ALL_FELL) <= set(p.index)


def test_the_live_copy_of_version3_is_the_scored_model():
    steps, about = live.load(ROOT / "models" / "live" / "snowfall3")
    scored = json.loads((ROOT / "models" / "snowfall3" / "model.json").read_text())
    assert about["made_from"] == scored["sha256"] and set(steps) == set(live.PARTS3)
    assert about["second_step"] == live.second_step3(steps) and len(steps["noaa3"].sites) == 97


def test_a_fault_in_the_upper_air_waits_first_and_never_costs_the_day(tmp_path, monkeypatch):
    daily = pytest.importorskip("daily")
    day = pd.Timestamp("2027-06-01")
    (tmp_path / "forecasts").mkdir()
    np.savez(tmp_path / "forecasts" / "2027-06-01.npz", meta=json.dumps({"day": "2027-06-01", "hour": 6}))

    def absent(*_):
        raise OSError("404")
    monkeypatch.setattr(daily, "fetch_air", absent)
    with pytest.raises(daily.NotYet):
        daily.get_air(tmp_path, day, patient=True)
    assert daily.get_air(tmp_path, day, patient=False) == (None, {}) and not list((tmp_path / "air").iterdir())


def test_a_fault_in_the_06_utc_run_falls_back_to_00_and_a_fault_in_00_does_not_pass(monkeypatch):
    import daily

    def broken(*a, **k):
        raise ValueError("a file that cannot be read")

    monkeypatch.setattr(daily.gefs_later, "member", broken)
    monkeypatch.setattr(daily.ai_weather, "_ecmwf_job", broken)
    day = pd.Timestamp("2027-06-01")
    assert daily._noaa((day, "c00", True)) is None and daily._ecmwf(("ifs", day, 6)) is None
    with pytest.raises(ValueError):
        daily._ecmwf(("ifs", day, 0))


def test_a_satellite_that_cannot_be_read_is_waited_for_and_then_left_out(monkeypatch):
    import daily

    def listing(sat, product, day):
        if sat == "n20":
            raise OSError("down")
        return {"20270601_t1300000": ("k", 2_000_000)}

    monkeypatch.setattr(daily.viirs_raw, "listing", listing)
    monkeypatch.setattr(daily.viirs_raw, "read_days", lambda sat, days: pd.DataFrame({"site_id": ["s0"], "sat": [sat]}))
    day = pd.Timestamp("2027-06-01")
    with pytest.raises(daily.NotYet):
        daily.fetch_images(day, need_all=True)
    passes, arrived, broken = daily.fetch_images(day, need_all=False)
    assert list(passes.sat) == ["n21"] and broken == ["n20"] and arrived == {"n20": False, "n21": True}


def test_a_file_cut_off_while_writing_is_not_kept(tmp_path):
    import daily

    def half(p):
        p.write_text("{")
        raise OSError("disk")

    with pytest.raises(OSError):
        daily.save(tmp_path / "x.json", half)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("days", [1, 2, 3, 4])
def test_ecmwf_features_hold_however_short_the_history_is(days):
    from maloti import ecmwf_rival

    sites = pd.read_csv(ROOT / "data" / "practice" / "sites.csv")
    ground = pd.read_csv(ROOT / "data" / "practice" / "gfs_orography.csv", index_col=0).to_numpy()
    rng = np.random.default_rng(0)
    runs = pd.date_range("2027-04-30", periods=days)
    f = {"runs": runs, "precip": rng.uniform(0, 2, (days, 1, 8, *ground.shape)), "temp": rng.uniform(260, 280, (days, 1, 8, *ground.shape))}
    d = ecmwf_rival.features(f, ground, sites)
    assert len(d) == days * len(sites)
