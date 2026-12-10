"""The research record: one static HTML page (no scripts, no network requests) plus record.json for machines.

It states what is known, what is sealed and what is unverified, in that order. A future public product should read record.json,
not re-derive anything.
"""
from __future__ import annotations

import html
from pathlib import Path

import pandas as pd

from maloti import __version__
from maloti.protocol import Protocol
from maloti.util import read_json, utc_now, write_json
from maloti.vault import LockError, read_attestations, read_ledger, stage_state, verify_lock
from maloti.workspace import Workspace

LABELS = {"seasonal": "Season only", "raw_calibrated": "Raw forecast (reference)", "weather_only": "Weather only", "weather_site_effects": "Weather and site intercepts",
          "terrain_logistic": "Terrain, logistic", "terrain_boosting": "Terrain, boosting", "raw_binary": "Raw 1 cm threshold",
          "persistence": "Persistence (last clear satellite look)", "terrain_persistence": "Terrain and persistence"}
STATE_TEXT = {"pass": "Passes", "inconclusive": "Inconclusive", "worse": "Worse", "unavailable": "Unavailable"}
MINUS = "−"


def esc(x) -> str:
    return html.escape(str(x))


def num(x, nd=3, sign=True) -> str:
    if x is None:
        return "n/a"
    if round(x, nd) == 0:
        return f"{0:.{nd}f}"
    s = f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"
    return s.replace("-", MINUS)


def span(iv, nd=3) -> str:
    return f"{num(iv[0], nd)} to {num(iv[1], nd)}" if iv else "n/a"


def label(name: str) -> str:
    return LABELS.get(name, name)


def collect(ws: Workspace) -> dict:
    proto: Protocol = ws.protocol()
    rd = ws.record_dir
    dev = read_json(rd / "development.json") if (rd / "development.json").exists() else None
    stages = []
    for s in proto.stages:
        f = rd / f"stage_{s.name}.json"
        stages.append({"name": s.name, "role": s.role, "train_years": list(s.train_years), "test_year": s.test_year, "state": stage_state(ws, s.name),
                       "result": read_json(f) if f.exists() else None})
    try:
        lock = verify_lock(ws, proto)
        lock_state = {"state": "valid", "frozen_utc": lock["frozen_utc"], "synthetic": lock["synthetic"], "code_sha256": lock["code_sha256"], "git_commit": lock.get("git_commit"),
                      "input_sha256": lock["input_sha256"]}
    except LockError as e:
        lock_state = {"state": "invalid" if ws.lock_path.exists() else "none", "detail": str(e)}
    att = read_attestations(ws)
    required = proto["gates"]["required_attestations"]
    audit = {}
    for name in ("forecast_snowfall", "year", "storm_visibility"):
        f = rd / f"audit_{name}.csv"
        if f.exists():
            audit[name] = pd.read_csv(f).to_dict(orient="records")
    synthetic = bool((dev or {}).get("synthetic") or lock_state.get("synthetic"))
    sites = []
    spec = (dev or {}).get("inputs") or {}
    if spec.get("sites") and ws.abs(spec["sites"]).exists():
        st = pd.read_csv(ws.abs(spec["sites"]))
        sm = rd / "audit_site_month.csv"
        ev = pd.read_csv(sm).groupby("site_id")[["development_events", "rows"]].sum() if sm.exists() else None
        for r in st.itertuples():
            e = ev.loc[r.site_id] if ev is not None and r.site_id in ev.index else None
            sites.append({"site_id": r.site_id, "latitude": float(r.latitude), "longitude": float(r.longitude), "elevation_m": float(r.elevation_m),
                          "development_events": None if e is None else int(e.development_events), "rows": None if e is None else int(e.rows)})
    return {"schema": "maloti.record/1", "maloti_version": __version__, "generated_utc": utc_now(), "synthetic": synthetic,
            "protocol": {"version": proto.version, "sha256": proto.sha256, "question": proto.raw.get("question", ""), "decision_rule": proto.raw.get("decision_rule", {})},
            "lock": lock_state, "attestations": {k: att.get(k) for k in required}, "required_attestations": required, "development": dev, "stages": stages, "audit": audit, "sites": sites,
            "ledger": read_ledger(ws)}


# ---------- svg ----------
def forest_svg(stage: dict) -> str:
    rows = [(n, m) for n, m in stage["metrics"].items() if "skill_95pct" in m and n != "seasonal"]
    lo = min([0.0] + [m["skill_95pct"][0] for _, m in rows]) - 0.02
    hi = max([0.0] + [m["skill_95pct"][1] for _, m in rows]) + 0.02
    x0, x1, rh = 14.0, 346.0, 64

    def X(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)

    parts = [f'<svg viewBox="0 0 360 {rh * len(rows) + 30}" role="img" aria-labelledby="ft fd" class="chart"><title id="ft">Brier skill against the raw forecast, with 95 percent intervals</title>'
             f'<desc id="fd">Each row is a model. The dot is the estimate and the line is the interval. Values to the right of the dashed line beat the raw forecast.</desc>']
    for i, (name, m) in enumerate(rows):
        y = 10 + i * rh
        cls = "pt-cand" if name == stage["candidate"] else "pt-sec" if name in stage["secondary"] else "pt-ctl"
        a, b = m["skill_95pct"]
        parts.append(f'<text x="{x0}" y="{y + 12}" class="t-lab">{esc(label(name))}</text>')
        parts.append(f'<text x="{x0}" y="{y + 29}" class="t-val">{num(m["skill_vs_reference"])}, 95% interval {span(m["skill_95pct"])}</text>')
        parts.append(f'<line x1="{X(0):.1f}" x2="{X(0):.1f}" y1="{y + 37}" y2="{y + 55}" class="zero"/>')
        parts.append(f'<line x1="{X(a):.1f}" x2="{X(b):.1f}" y1="{y + 46}" y2="{y + 46}" class="ci {cls}"/>')
        parts.append(f'<circle cx="{X(m["skill_vs_reference"]):.1f}" cy="{y + 46}" r="4.5" class="dot {cls}"/>')
    parts.append(f'<text x="{x0}" y="{rh * len(rows) + 22}" class="t-ax">Tick marks zero (the raw forecast). Right is better.</text></svg>')
    return "".join(parts)


def reliability_svg(stage: dict) -> str:
    size, pad = 340, 36
    plot = size - 2 * pad
    legend_h = 62

    def X(v):
        return pad + v * plot

    def Y(v):
        return size - pad - v * plot

    parts = [f'<svg viewBox="0 0 {size} {size + legend_h}" role="img" aria-labelledby="rt rd" class="chart"><title id="rt">Reliability: predicted probability against observed frequency</title>'
             f'<desc id="rd">Points on the diagonal mean predicted probabilities match what happened.</desc>',
             f'<rect x="{pad}" y="{pad}" width="{plot}" height="{plot}" class="frame"/>',
             f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" class="zero"/>']
    for v in (0, 0.5, 1):
        parts.append(f'<text x="{X(v)}" y="{size - pad + 16}" text-anchor="middle" class="t-ax">{v:g}</text><text x="{pad - 8}" y="{Y(v) + 4}" text-anchor="end" class="t-ax">{v:g}</text>')
    legend_y = size + 10
    for name, cls in ((stage["reference"], "pt-ctl"), ("weather_only", "pt-sec"), (stage["candidate"], "pt-cand")):
        pts = [r for r in stage["reliability"] if r["model"] == name]
        if not pts:
            continue
        parts.append(f'<line x1="{pad}" x2="{pad + 18}" y1="{legend_y}" y2="{legend_y}" class="line {cls}"/>'
                     f'<circle cx="{pad + 9}" cy="{legend_y}" r="3" class="dot {cls}"/>'
                     f'<text x="{pad + 26}" y="{legend_y + 4}" class="t-ax">{esc(label(name))}</text>')
        legend_y += 18
        path = " ".join(f'{X(r["mean_p"]):.1f},{Y(r["event_rate"]):.1f}' for r in pts)
        parts.append(f'<polyline points="{path}" class="line {cls}"/>')
        parts += [f'<circle cx="{X(r["mean_p"]):.1f}" cy="{Y(r["event_rate"]):.1f}" r="3" class="dot {cls}"><title>{esc(label(name))}: predicted {r["mean_p"]:.2f}, observed {r["event_rate"]:.2f}, n {r["n"]}</title></circle>' for r in pts]
    parts.append(f'<text x="{size / 2}" y="{size - 4}" text-anchor="middle" class="t-ax">Predicted probability</text>'
                 f'<text x="10" y="{size / 2}" text-anchor="middle" class="t-ax" transform="rotate(-90 10 {size / 2})">Observed frequency</text></svg>')
    return "".join(parts)


def bins_svg(rows: list[dict]) -> str:
    rh, x0, x1 = 44, 14.0, 346.0
    parts = [f'<svg viewBox="0 0 360 {rh * len(rows) + 6}" role="img" aria-labelledby="bt" class="chart"><title id="bt">Share of site-days usable, by forecast snowfall</title>']
    for i, r in enumerate(rows):
        y = 4 + i * rh
        share = r["eligible_share"] or 0.0
        parts.append(f'<text x="{x0}" y="{y + 12}" class="t-lab">Forecast snowfall {esc(r["forecast_snowfall_bin"])} cm</text>'
                     f'<text x="{x1}" y="{y + 12}" text-anchor="end" class="t-val">{share:.0%} usable of {int(r["rows"])}</text>'
                     f'<rect x="{x0}" y="{y + 20}" width="{x1 - x0}" height="8" class="track"/><rect x="{x0}" y="{y + 20}" width="{(x1 - x0) * share:.1f}" height="8" class="fill"/>')
    parts.append("</svg>")
    return "".join(parts)


# ---------- sections ----------
def chip(state: str, text: str | None = None) -> str:
    return f'<span class="chip s-{esc(state)}">{esc(text or STATE_TEXT.get(state, state))}</span>'


def row(title: str, detail: str, state: str, text: str | None = None) -> str:
    return f'<li class="row"><div><strong>{esc(title)}</strong><span class="sub">{detail}</span></div>{chip(state, text)}</li>'


def headline(rec: dict, primary: dict | None) -> tuple[str, str]:
    prefix = "Synthetic run: " if rec["synthetic"] else ""
    if not primary or not primary["result"]:
        return (prefix + "the test seasons are still sealed" if prefix else "The test seasons are still sealed",
                "Only the development years have been analysed. Nothing has been scored on a test season, so there is no result to report yet.")
    r = primary["result"]
    v = r["verdict"]
    titles = {"supported": "Terrain features show skill beyond site climatology", "not_supported": "Terrain features are not shown to add skill beyond site climatology",
              "inconclusive": "The evidence on terrain features is inconclusive", "underpowered": "Too few snow events to judge"}
    m = r["metrics"][r["candidate"]]
    detail = (f"{v['plain']} Trained on {', '.join(map(str, r['train_years']))}, scored on {r['test_year']} ({r['events_test']} snow site-days). "
              f"{label(r['candidate'])}: Brier skill {num(m['skill_vs_reference'])} against the raw forecast, 95% interval {span(m['skill_95pct'])}.")
    t = titles[v["status"]]
    return (prefix + t[0].lower() + t[1:] if prefix else t), detail


def sites_svg(sites: list[dict]) -> str:
    """A plain map of the sampling sites: position from coordinates, shade from elevation, size from development snow days."""
    lons, lats = [r["longitude"] for r in sites], [r["latitude"] for r in sites]
    elev = [r["elevation_m"] for r in sites]
    w, h, pad = 340, 450, 40
    import math
    k = math.cos(math.radians(sum(lats) / len(lats)))
    dx, dy = (max(lons) - min(lons)) * k or 1, (max(lats) - min(lats)) or 1
    band = 44  # caption space under the plot
    sc = min((w - 2 * pad) / dx, (h - 2 * pad - band) / dy)
    ox, oy = (w - dx * sc) / 2, (h - band - dy * sc) / 2
    emin, emax = min(elev), max(elev)
    evs = [r["development_events"] or 0 for r in sites]
    top = max(evs) or 1
    parts = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-labelledby="mt md" class="chart map"><title id="mt">Sampling sites</title>'
             '<desc id="md">Each circle is a site. Darker means higher ground. Larger means more snow site-days in the development year.</desc>']
    for r, e in zip(sites, evs, strict=True):
        x = ox + (r["longitude"] - min(lons)) * k * sc
        y = oy + (max(lats) - r["latitude"]) * sc
        t = 0.5 if emax == emin else (r["elevation_m"] - emin) / (emax - emin)
        rad = 6 + 12 * (e / top) ** 0.5
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" class="site" style="fill-opacity:{0.35 + 0.65 * t:.2f}"><title>{esc(r["site_id"])}: {r["elevation_m"]:.0f} m, {e} development snow site-days</title></circle>'
                     f'<text x="{x + rad + 4:.1f}" y="{y + 4:.1f}" class="t-ax">{esc(r["site_id"])}</text>')
    parts.append(f'<text x="{pad}" y="{h - 22}" class="t-ax">Darker is higher ground ({emin:.0f} to {emax:.0f} m).</text>'
                 f'<text x="{pad}" y="{h - 6}" class="t-ax">Larger is more snow days in the development year.</text></svg>')
    return "".join(parts)


NAV = [("overview", "Overview", '<path d="M4 11l8-7 8 7v9H4z"/>'), ("evidence", "Evidence", '<path d="M4 19V9m6 10V5m6 14v-7m4 7H3"/>'),
       ("sites", "Sites", '<path d="M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>'),
       ("record", "Record", '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h7M9 17h7"/>')]


def ladder(rec: dict) -> str:
    lock, dev = rec["lock"], rec["development"]
    att_ok = sum(1 for v in rec["attestations"].values() if v and v["value"] == "yes")
    n_att = len(rec["required_attestations"])
    steps = [("Data", "Observations and forecasts loaded" if dev else "Not loaded yet", "pass" if dev else "todo"),
             ("Development", f"{dev['power']['events']} snow site-days in the development year" if dev else "Audit not run", ("pass" if dev["power"]["ok"] else "worse") if dev else "todo"),
             ("Gates", f"{att_ok} of {n_att} verified by a person" + (", waived for synthetic data" if rec["synthetic"] else ""), "pass" if (att_ok == n_att or rec["synthetic"]) and dev else "todo"),
             ("Freeze", "Protocol, code and inputs fixed" if lock["state"] == "valid" else "Changed since freezing" if lock["state"] == "invalid" else "Not frozen", {"valid": "pass", "invalid": "worse"}.get(lock["state"], "todo"))]
    for st in rec["stages"]:
        r = st["result"]
        sub = f"Train {', '.join(map(str, st['train_years']))}, test {st['test_year']}. " + {"sealed": "Sealed", "opened": "Opened once", "errored": "Retry allowed"}[st["state"]]
        if r and r["holdout_status"] == "reopened_not_a_clean_holdout":
            sub = f"Train {', '.join(map(str, st['train_years']))}, test {st['test_year']}. Reopened, no longer a clean holdout"
        steps.append((("Primary test" if st["role"] == "primary" else "Model upgrade check"), sub, "pass" if st["state"] == "opened" else "todo"))
    items = "".join(f'<li class="step s-{state}"><span class="node"></span><div><strong>{esc(t)}</strong><span class="sub">{esc(d)}</span></div></li>' for t, d, state in steps)
    return f'<ol class="ladder">{items}</ol>'


def lights(pr: dict | None) -> str:
    names = {"vs_reference": "Raw forecast", "vs_weather_only": "Weather only", "unseen_vs_weather_only": "Unseen sites"}
    if not pr or not pr["verdict"]["checks"]:
        return ""
    cells = "".join(f'<li class="light s-{esc(c["state"])}"><span class="lamp"></span><strong>{esc(names[c["id"]])}</strong><span class="sub">{esc(STATE_TEXT.get(c["state"], c["state"]))}</span></li>' for c in pr["verdict"]["checks"])
    return f'<ul class="lights" aria-label="Three checks on the terrain model">{cells}</ul>'


def build_html(rec: dict) -> str:
    primary = next((s for s in rec["stages"] if s["role"] == "primary"), None)
    pr = primary["result"] if primary else None
    h1, lede = headline(rec, primary)
    lock = rec["lock"]
    dev = rec["development"]
    banner = '<p class="banner">This page was produced from synthetic data. It checks that the software works. It says nothing about snow in the Maloti-Drakensberg.</p>' if rec["synthetic"] else ""
    pill = '<span class="pill warn">Synthetic data</span>' if rec["synthetic"] else '<span class="pill">Exploratory research</span>'

    overview = (f'<section class="view" id="overview">{banner}<h1>{esc(h1)}</h1><p class="lede">{esc(lede)}</p>{lights(pr)}'
                f'<h2>Progress</h2>{ladder(rec)}</section>')

    ev = []
    if pr:
        v = pr["verdict"]
        if v["checks"]:
            checks = "".join(row(c["label"], f"{esc(c['unit'])}: {span(c['interval'], 4 if 'difference' in c['unit'] else 3)}" if c["interval"] else "Not computed", c["state"]) for c in v["checks"])
            ev.append(f'<h2>Three checks on the terrain model</h2><p class="sub">All three must pass for the evidence to count as supportive. A pass means the 95% interval is entirely above zero.</p><ul class="rows">{checks}</ul>'
                      f'<p class="sub">Context, not a pass mark: against weather plus a free intercept per site, the Brier difference is {span(v["context"]["terrain_vs_site_effects"], 4)}. '
                      'Free site intercepts are more flexible than four terrain columns, so they can win without terrain physics being wrong.</p>')
        ev.append(f'<h2>How the models compare</h2><p class="sub">Brier skill against the raw forecast, test season {pr["test_year"]}. Higher is better and zero means no gain.</p>{forest_svg(pr)}'
                  '<details><summary>Numbers</summary><table><thead><tr><th>Model</th><th class="num">Brier</th><th class="num">Skill</th><th class="num">AUC</th></tr></thead><tbody>'
                  + "".join(f'<tr><td>{esc(label(n))}</td><td class="num">{m["brier"]:.4f}</td><td class="num">{num(m.get("skill_vs_reference"))}</td><td class="num">{m["roc_auc"]:.3f}</td></tr>' for n, m in pr["metrics"].items())
                  + "</tbody></table></details>")
        u = pr["unseen_site"]
        if u.get("status") == "ok":
            body = "".join(f'<tr><td>{esc(label(n))}</td><td class="num">{num(m["skill_vs_reference"])}</td><td class="num">{span(m["skill_95pct"])}</td></tr>' for n, m in u["models"].items() if "skill_vs_reference" in m)
            ev.append(f'<h2>Sites the model never saw</h2><p class="sub">Each site and its neighbours within {u["buffer_km"]:g} km are held out of training, then scored in the test season. {u["held_out_sites"]} sites.</p>'
                      f'<table><thead><tr><th>Model</th><th class="num">Skill</th><th class="num">95% interval</th></tr></thead><tbody>{body}</tbody></table>')
        riv = pr.get("rival")
        if riv:
            rm = riv["model"]
            body = "".join(row(label(n), f"Brier difference against persistence: {span(riv[f'{n}_vs_{rm}']['delta_brier_95pct'], 4)}", riv[f"{n}_vs_{rm}"]["state"])
                           for n in (pr["candidate"], "terrain_persistence") if f"{n}_vs_{rm}" in riv)
            ev.append(f'<h2>Against the last satellite picture</h2><p class="sub">The rival forecasts snow from the newest clear satellite look taken before the forecast run '
                      f'(at least {riv["image_lag_days"]} days before the target day, at most {riv["max_age_days"]} looks back) and the season. '
                      'This is a product check, not part of the terrain verdict.</p>'
                      f'<ul class="rows">{body}</ul>')
        leads = pr.get("secondary_leads") or {}
        if leads:
            def lead_row(k, lr):
                if lr["status"] != "ok":
                    return f'<tr><td>{esc(k)} days</td><td colspan="3">{esc(lr["status"].replace("_", " "))}</td></tr>'
                m = lr["metrics"][lr["candidate"]]
                return (f'<tr><td>{esc(k)} days</td><td class="num">{num(m["skill_vs_reference"])}</td><td class="num">{span(m["skill_95pct"])}</td>'
                        f'<td>{esc(lr["verdict"]["status"].replace("_", " "))}</td></tr>')
            body = "".join(lead_row(k, lr) for k, lr in leads.items())
            ev.append(f'<h2>Longer lead times</h2><p class="sub">Secondary endpoints, pre-registered. The same three checks at each lead, reported separately; only the '
                      f'{pr.get("lead_days", 1)} day lead decides the verdict above.</p><table><thead><tr><th>Lead</th><th class="num">Skill</th><th class="num">95% interval</th>'
                      f'<th>Verdict</th></tr></thead><tbody>{body}</tbody></table>')
        sens = [x for x in pr.get("label_sensitivity") or [] if x["status"] == "ok"]
        if sens:
            body = "".join(f'<tr><td>NDSI at least {x["ndsi_threshold"]:g}</td><td class="num">{x["events_test"]}</td><td class="num">{span(x["skill_95pct"])}</td></tr>' for x in sens)
            ev.append('<h2>Does the snow threshold matter?</h2><p class="sub">The terrain model against the raw forecast, refitted with the snow label made at a looser NDSI threshold.</p>'
                      f'<table><thead><tr><th>Label</th><th class="num">Events</th><th class="num">Skill 95% interval</th></tr></thead><tbody>{body}</tbody></table>')
        ev.append(f'<h2>Calibration</h2><p class="sub">Do stated probabilities match how often snow was seen? Test season {pr["test_year"]}.</p>{reliability_svg(pr)}')
    mu = next((s for s in rec["stages"] if s["role"] == "robustness" and s["result"]), None)
    if mu:
        r = mu["result"]
        m = r["metrics"][r["candidate"]]
        cyc = "".join(f'<tr><td>{esc(k)}</td><td class="num">{v["n"]}</td><td class="num">{v["events"]}</td><td class="num">{num(v.get("skill"))}</td></tr>' for k, v in r["ifs_cycle_split"].items())
        ev.append(f'<h2>Model upgrade check</h2><p class="sub">Train {", ".join(map(str, r["train_years"]))}, test {r["test_year"]}. {esc(label(r["candidate"]))}: skill {num(m["skill_vs_reference"])} (95% {span(m["skill_95pct"])}). '
                  f'Verdict: {esc(r["verdict"]["status"].replace("_", " "))}.</p><table><thead><tr><th>Forecast model version (assumed)</th><th class="num">Rows</th><th class="num">Events</th><th class="num">Skill</th></tr></thead><tbody>{cyc}</tbody></table>')
    if dev and dev["blocked_cv"].get("status") == "ok":
        cv = dev["blocked_cv"]
        body = "".join(f'<tr><td>{esc(label(n))}</td><td class="num">{num(m["skill_vs_reference"])}</td><td class="num">{span(m["skill_95pct"])}</td></tr>' for n, m in cv["models"].items() if "skill_vs_reference" in m)
        ev.append(f'<h2>Development check</h2><p class="sub">Development years only. One site and its neighbours held out per month block, with a {cv["gap_days"]} day gap. Deliberately pessimistic. {cv["held_out_sites"]} sites.</p>'
                  f'<table><thead><tr><th>Model</th><th class="num">Skill</th><th class="num">95% interval</th></tr></thead><tbody>{body}</tbody></table>')
    if not ev:
        ev.append('<h2>No evidence yet</h2><p class="sub">Test seasons are sealed. Nothing has been scored on them, so there are no comparisons to show.</p>')
    evidence = '<section class="view" id="evidence">' + "".join(f'<div class="block">{x}</div>' for x in ev) + "</section>"

    sites = ""
    if rec["sites"]:
        sites += f'<div class="block"><h2>Sampling sites</h2><p class="sub">{len(rec["sites"])} fixed sites. The selection is illustrative, not a representative sample of the region.</p>{sites_svg(rec["sites"])}</div>'
    fs = rec["audit"].get("forecast_snowfall")
    if fs:
        sites += ('<div class="block"><h2>Where the data thin out</h2><p class="sub">Only days with enough clear sky can be scored. If storm days are mostly cloudy, this endpoint mostly measures snow that stays after storms.</p>'
                  f"{bins_svg(fs)}</div>")
    sv = rec["audit"].get("storm_visibility")
    if sv:
        body = "".join(f'<tr><td>{r["year"]}</td><td class="num">{r["storm_site_days"]}</td><td class="num">{num(r["clear_share_storm"], 2, False)}</td>'
                       f'<td class="num">{num(r["clear_share_calm"], 2, False)}</td><td class="num">{num(r["storm_seen_share"], 2, False)}</td></tr>' for r in sv)
        sites += ('<div class="block"><h2>Is the satellite blind on storm days?</h2><p class="sub">Storm days are days with at least 1 cm of forecast snow. '
                  'If they are much cloudier than calm days, the label mostly sees snow that outlasts the storm. The last column is the share of storm site-days '
                  f'with a clear look within {sv[0]["storm_seen_within_days"]} days.</p><table><thead><tr><th>Season</th><th class="num">Storm site-days</th>'
                  f'<th class="num">Clear, storm</th><th class="num">Clear, calm</th><th class="num">Seen soon after</th></tr></thead><tbody>{body}</tbody></table></div>')
    empty = '<h2>No site data yet</h2><p class="sub">Run the development analysis to see the sites and coverage.</p>'
    sites = f'<section class="view" id="sites">{sites or empty}</section>'

    att = "".join(f'<tr><td>{esc(k)}</td><td>{esc((v or {}).get("value", "missing"))}</td><td>{esc((v or {}).get("note", ""))}</td></tr>' for k, v in rec["attestations"].items())
    led = "".join(f'<tr><td>{esc(e["utc"])}</td><td>{esc(e["event"])}</td><td>{esc(e["stage"])}</td></tr>' for e in rec["ledger"]) or '<tr><td colspan="3">No test stage has been opened.</td></tr>'
    hashes = "".join(f'<tr><td>{esc(p)}</td><td class="mono">{esc(h[:16])}</td></tr>' for p, h in (lock.get("input_sha256") or {}).items())
    limits = ('<h2>Limits</h2><ul class="plain"><li>The target is satellite-detected snow-covered pixels on clear days, not snowfall, snow depth or road safety.</li>'
              '<li>Intervals come from a bootstrap over week-long blocks of one season. A few storms drive them, so treat them as a guide.</li>'
              '<li>Forecasts are fixed-run hindcasts from a provider, not a historical record of operational forecasts.</li>'
              '<li>Twenty sites in one region say little about other places until tested there.</li>'
              '<li>This page supports a research question. It is not a forecast and gives no travel or safety guidance.</li></ul>')
    record = ('<section class="view" id="record"><div class="block"><h2>Provenance</h2>'
              f'<details><summary>Gates verified by a person</summary><table><thead><tr><th>Gate</th><th>Value</th><th>Note</th></tr></thead><tbody>{att}</tbody></table></details>'
              f'<details><summary>Test stage ledger</summary><table><thead><tr><th>UTC</th><th>Event</th><th>Stage</th></tr></thead><tbody>{led}</tbody></table></details>'
              f'<details><summary>Input files</summary><table><thead><tr><th>File</th><th>SHA-256</th></tr></thead><tbody>{hashes or "<tr><td colspan=2>No lock yet.</td></tr>"}</tbody></table></details>'
              f'<details><summary>Question and decision rule</summary><p>{esc(rec["protocol"]["question"])}</p><p class="sub">{esc(rec["protocol"]["decision_rule"].get("otherwise", ""))}</p></details>'
              f'<p class="sub">Protocol {esc(rec["protocol"]["version"])}, hash {esc(rec["protocol"]["sha256"][:12])}.</p></div>'
              f'<div class="block">{limits}</div>'
              f'<footer>Generated by maloti {esc(rec["maloti_version"])} at {esc(rec["generated_utc"])} UTC. Static page, no scripts, no external requests.</footer></section>')

    nav = "".join(f'<a href="#{k}" class="tab" data-v="{k}"><svg viewBox="0 0 24 24" aria-hidden="true">{ico}</svg><span>{t}</span></a>' for k, t, ico in NAV)
    shell = (f'<div class="shell"><nav class="nav" aria-label="Sections"><div class="brand"><span class="mark">Maloti Earth</span><span class="by">Independent research</span></div>{nav}</nav>'
             f'<main><header class="top"><span class="mark">Maloti Earth</span>{pill}</header>{overview}{evidence}{sites}{record}</main></div>')
    return PAGE.replace("{{TITLE}}", esc(h1)).replace("{{BODY}}", shell)


def render_report(ws: Workspace) -> Path:
    rec = collect(ws)
    ws.record_dir.mkdir(parents=True, exist_ok=True)
    write_json(ws.record_dir / "record.json", rec)
    path = ws.record_dir / "report.html"
    path.write_text(build_html(rec), encoding="utf-8")
    return path


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="color-scheme" content="light dark">
<title>{{TITLE}} | Maloti Earth</title>
<style>
:root{--bg:#f4f3ef;--surface:#fbfaf7;--ink:#14202b;--mut:#5a6672;--rule:#dcd9d1;--acc:#1f4e79;--ok:#2d6a4f;--warn:#8a5a00;--bad:#8c2f39;--panel:#ebe8e0;--nav:#14202b;--navink:#d7dee5}
@media (prefers-color-scheme:dark){:root{--bg:#0f1418;--surface:#151b21;--ink:#e6e8ea;--mut:#98a3ad;--rule:#27303a;--acc:#8fb7e0;--ok:#7fc4a0;--warn:#e0b25a;--bad:#e08a93;--panel:#1c242c;--nav:#0b0f13;--navink:#b8c2cc}}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-variant-numeric:tabular-nums}
em,i,cite,address,dfn{font-style:normal}a{color:inherit;text-decoration:none}
.shell{min-height:100vh}
main{max-width:720px;margin:0 auto;padding:14px 18px calc(96px + env(safe-area-inset-bottom))}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:6px 0 2px}
.mark{font-weight:650;letter-spacing:.01em}
.pill{border:1px solid var(--rule);border-radius:999px;padding:3px 11px;font-size:13px;color:var(--mut)}.pill.warn{color:var(--warn);border-color:var(--warn)}
.banner{background:var(--panel);border-left:3px solid var(--warn);margin:10px 0 0;padding:12px 14px;border-radius:4px}
h1{font-size:27px;line-height:1.2;margin:22px 0 10px;font-weight:650;letter-spacing:-.012em}
h2{font-size:18px;margin:0 0 6px;font-weight:650}
.lede{margin:0 0 4px;color:var(--mut);font-size:17px}.sub{display:block;color:var(--mut);font-size:14px;margin:2px 0 10px}p.sub{margin:2px 0 12px}
/* views, no scripts: the URL hash picks one, overview is the default */
.view{display:none}.view:target{display:block}main:not(:has(.view:target)) #overview{display:block}
.block{background:var(--surface);border:1px solid var(--rule);border-radius:14px;padding:18px 16px;margin-top:14px}
#overview>h2{margin-top:30px}
.rows{list-style:none;margin:0;padding:0}.row{display:flex;justify-content:space-between;gap:14px;align-items:flex-start;padding:11px 0;border-bottom:1px solid var(--rule)}.row:last-child{border-bottom:0}
.row strong{display:block;font-weight:600}.row .sub{margin:2px 0 0}
.chip{flex:none;font-size:12.5px;border:1px solid currentColor;border-radius:5px;padding:2px 8px;white-space:nowrap}
.s-pass{color:var(--ok)}.s-worse{color:var(--bad)}.s-inconclusive,.s-unavailable{color:var(--warn)}.s-todo{color:var(--mut)}
/* three lights */
.lights{list-style:none;margin:22px 0 0;padding:0;display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.light{background:var(--surface);border:1px solid var(--rule);border-radius:14px;padding:14px 12px;display:flex;flex-direction:column;gap:2px}
.light strong{color:var(--ink);font-size:14.5px;font-weight:600}.light .sub{margin:0;color:currentColor;font-size:13px}
.lamp{width:12px;height:12px;border-radius:50%;background:currentColor;margin-bottom:8px;box-shadow:0 0 0 4px color-mix(in srgb,currentColor 16%,transparent)}
/* progress ladder */
.ladder{list-style:none;margin:10px 0 0;padding:0 0 0 4px}
.step{position:relative;display:flex;gap:14px;padding:0 0 20px}.step:last-child{padding-bottom:0}
.step:not(:last-child)::before{content:"";position:absolute;left:7px;top:20px;bottom:-4px;width:2px;background:var(--rule)}
.node{flex:none;width:14px;height:14px;border-radius:50%;margin-top:4px;border:2px solid currentColor;background:var(--bg)}
.step.s-pass .node{background:currentColor}
.step strong{display:block;color:var(--ink);font-weight:600}.step .sub{margin:1px 0 0}
table{border-collapse:collapse;width:100%;font-size:14px;margin-top:6px}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--rule);vertical-align:top}
th{color:var(--mut);font-weight:550}.num{text-align:right;white-space:nowrap}.mono{font-family:ui-monospace,Consolas,monospace;font-size:12.5px}
details{border-top:1px solid var(--rule);padding:10px 0}details:first-of-type{border-top:0}summary{cursor:pointer;font-weight:600}
.plain{margin:6px 0 0;padding-left:20px;color:var(--mut)}.plain li{margin:6px 0}
.chart{width:100%;height:auto;max-width:460px;display:block;margin:6px 0 8px}
.chart .zero{stroke:var(--mut);stroke-dasharray:4 4;stroke-width:1}.chart .frame{fill:none;stroke:var(--rule)}
.chart .t-lab{font-size:13.5px;fill:var(--ink)}.chart .t-val{font-size:12px;fill:var(--mut)}.chart .t-ax{font-size:11.5px;fill:var(--mut)}
.chart .ci,.chart .line{stroke-width:2.5;fill:none;stroke-linecap:round}.chart .pt-cand{stroke:var(--acc);fill:var(--acc)}.chart .pt-sec{stroke:var(--ok);fill:var(--ok)}.chart .pt-ctl{stroke:var(--mut);fill:var(--mut)}
.chart .dot{stroke:none}.chart polyline.line{fill:none}.chart .track{fill:var(--panel)}.chart .fill{fill:var(--acc)}
.chart .site{fill:var(--acc);stroke:var(--acc);stroke-width:1}.chart.map{max-width:380px}
footer{margin-top:28px;color:var(--mut);font-size:13px}
/* navigation: bottom bar on phones, side rail on wide screens */
.nav{position:fixed;z-index:5;left:0;right:0;bottom:0;display:flex;background:var(--nav);color:var(--navink);padding:6px 6px calc(6px + env(safe-area-inset-bottom));border-top:1px solid #000}
.nav .brand{display:none}
.tab{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:7px 4px;border-radius:10px;font-size:12px}
.tab svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.tab:focus-visible{outline:2px solid var(--acc);outline-offset:-2px}
body:has(#overview:target) .tab[data-v=overview],body:has(#evidence:target) .tab[data-v=evidence],body:has(#sites:target) .tab[data-v=sites],body:has(#record:target) .tab[data-v=record],
body:not(:has(.view:target)) .tab[data-v=overview]{background:rgba(255,255,255,.12);color:#fff}
@media (min-width:900px){
 .nav{top:0;right:auto;bottom:0;width:224px;flex-direction:column;padding:26px 14px;border-top:0;gap:4px}
 .nav .brand{display:flex;flex-direction:column;margin:0 10px 26px}.nav .brand .mark{color:#fff;font-size:18px}.nav .brand .by{font-size:12.5px;color:var(--navink);opacity:.8}
 .tab{flex:none;flex-direction:row;gap:12px;padding:10px 12px;font-size:14.5px}
 main{margin-left:224px;max-width:none;padding:34px 48px 60px}main>*{max-width:720px}
 .top .mark{display:none}h1{font-size:34px}
}
@media print{.view{display:block!important}.nav{display:none}main{margin:0}}
</style></head><body>
{{BODY}}
</body></html>
"""
