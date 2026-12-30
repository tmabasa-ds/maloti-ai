"use client";

import { useEffect, useMemo, useState } from "react";
import { RidgeMap } from "./RidgeMap";
import { SITES } from "@/lib/practice";
import type { Interval } from "@/lib/types";

/** Written each afternoon by .github/workflows/live.yml to the branch `live` (scripts/live/summary.py). */
const REPO = "tmabasa-ds/maloti-ai";
const SOURCE = `https://raw.githubusercontent.com/${REPO}/live/latest.json`;
const MODELS = { maloti: "Maloti", noaa: "NOAA with the terrain", ecmwf: "ECMWF with the terrain", ecmwf_ens: "ECMWF’s ensemble with the terrain", both: "NOAA and ECMWF averaged", satellite: "Satellites alone" } as const;

export type Judged = { mornings: number; snowy: number; snowy_days: number; enough: boolean; error?: Record<string, number>; over?: Record<string, { removed: number; range: Interval }> };
type Scores = { days: number; missed: number; cover?: Record<"sentinel2" | "own_record", Judged>; fell?: Record<"sentinel2" | "own_record", Judged> };
interface Latest {
  schema: "maloti.live-site/1";
  published: number;
  newest: { for: string; kind: "rehearsal" | "live"; made_at: string; forecast_runs: string; newest_image: string | null; sites: { id: string; cover: Record<"maloti" | "ecmwf_ens" | "noaa", number>; fell: Record<"maloti" | "ecmwf", number> }[] };
  days: { for: string; in_time: boolean; logged_at: string | null; url: string | null; highest: Record<"maloti" | "ecmwf" | "ecmwf_ens" | "noaa", number> }[];
  rehearsal: Scores;
  live: Scores;
}

const day = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
const clock = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Johannesburg" });
/** The model is built for May to September and scored from May 2027, so before then and each summer the page gives no numbers. */
const inSeason = (now: Date) => {
  const d = now.toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" });
  return d >= "2027-05-01" && d.slice(5, 7) >= "05" && d.slice(5, 7) <= "09";
};
const MONTH_LETTERS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"];

/** Outside the season: what the page is waiting for, and where today sits in the year. */
function OffSeason({ now }: { now: Date | null }) {
  const [y, m, d] = now ? now.toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" }).split("-").map(Number) as [number, number, number] : [0, 0, 0];
  const back = Math.max(2027, m > 9 ? y + 1 : y);
  return (
    <div className="offseason">
      <div className="offseason-head">
        <div>
          <h2>Off season</h2>
          <p>Forecasts are not meaningful in summer.</p>
        </div>
        {now && <p className="offseason-back">Forecasts return<strong>1 May {back}</strong></p>}
      </div>
      <div className="year" role="img" aria-label="The forecast season runs from May to September.">
        {MONTH_LETTERS.map((letter, i) => (
          <span key={i} className={i >= 4 && i <= 8 ? "in" : undefined}>
            {now && i === m - 1 && <i style={{ left: `${(100 * (d - 0.5)) / 31}%` }} />}
            <b>{letter}</b>
          </span>
        ))}
      </div>
      <p className="year-key"><span className="key-in" />Forecast season, May to September{now && <><span className="key-now" />Today</>}</p>
    </div>
  );
}

const PLAIN_SITES = SITES.map((s) => ({ ...s, development_events: 0 }));
const chance = (v: number) => (v < 0.005 ? "under 1%" : `${Math.round(v * 100)}%`);

/** Whole percentages, with a sign only when the other forecast did better. */
const whole = (v: number) => `${Math.round(100 * v)}%`.replace("-", "\u2212");

export function ScoreTable({ s }: { s: Judged }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Forecast</th><th className="num">Error Maloti removes</th><th className="num">95% range</th></tr></thead>
        <tbody>
          {Object.entries(s.over ?? {}).map(([m, g]) => (
            <tr key={m}><td>{MODELS[m as keyof typeof MODELS] ?? m}</td><td className="num">{whole(g.removed)}</td><td className="num">{whole(g.range[0])} to {whole(g.range[1])}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Live() {
  const [data, setData] = useState<Latest | null>(null);
  const [failed, setFailed] = useState(false);
  const [now, setNow] = useState<Date | null>(null);
  useEffect(() => setNow(new Date()), []);
  const season = now !== null && inSeason(now);
  useEffect(() => {
    fetch(SOURCE).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((d: Latest) => { if (d.schema !== "maloti.live-site/1") throw new Error("schema"); setData(d); })
      .catch(() => setFailed(true));
  }, []);
  const rows = useMemo(() => (data ? [...data.newest.sites].sort((a, b) => b.cover.maloti - a.cover.maloti) : []), [data]);
  const dots = useMemo(() => {
    const by = new Map(rows.map((r) => [r.id, r.cover.maloti]));
    return SITES.map((s) => ({ ...s, development_events: (by.get(s.site_id) ?? 0) * 100 }));
  }, [rows]);
  if (!season) return (
    <section className="section section-off">
      <OffSeason now={now} />
      <figure className="mapfig">
        <RidgeMap sites={PLAIN_SITES} max={1} />
        <figcaption>The {SITES.length} sites the forecast covers.</figcaption>
      </figure>
    </section>
  );
  if (failed) return <section className="section"><p className="sub">The forecast could not be loaded just now. The files are on <a className="textlink" href={`https://github.com/${REPO}/tree/live/outlooks`}>GitHub</a>.</p></section>;
  if (!data) return <section className="section" aria-busy="true"><p className="sub">Loading the forecast.</p></section>;
  const n = data.newest, top = rows[0]!;
  const fresh = n.sites.reduce((a, b) => (b.fell.maloti > a.fell.maloti ? b : a));
  const likely = (m: "maloti" | "ecmwf_ens") => n.sites.filter((r) => r.cover[m] >= 0.5).length;
  const s2 = data.live.days > 0 ? data.live.cover?.sentinel2 : undefined;
  return (
    <section className="section">
      <figure className="mapfig">
        <RidgeMap sites={dots} max={100} />
        <figcaption>Morning of {day(n.for)}, made {clock(n.made_at)} South African time. One dot for each of {SITES.length} sites; a larger dot is a higher chance of snow on the ground.</figcaption>
      </figure>
      <div className="scroll">
        <table className="tight forecast">
          <thead><tr><th></th><th className="num">Maloti</th><th className="num">ECMWF</th></tr></thead>
          <tbody>
            <tr><td>Sites where snow on the ground is likely (50% or more)</td><td className="num">{likely("maloti")}</td><td className="num">{likely("ecmwf_ens")}</td></tr>
            <tr><td>Snow on the ground, highest site ({top.id})</td><td className="num">{chance(top.cover.maloti)}</td><td className="num">{chance(top.cover.ecmwf_ens)}</td></tr>
            <tr className="snow"><td>Fresh snow, highest site ({fresh.id})</td><td className="num">{chance(fresh.fell.maloti)}</td><td className="num">{chance(fresh.fell.ecmwf)}</td></tr>
          </tbody>
        </table>
      </div>
      <p className="sub" style={{ marginTop: 24 }}>
        {s2?.over ? <>Scored since 1 May 2027. The result is final after 30 September 2027.</> : <>Scoring runs from 1 May to 30 September 2027.</>}{" "}
        <a className="textlink" href={`https://github.com/${REPO}/tree/live/outlooks`}>Every forecast, logged before the snow is seen</a>.
      </p>
      {s2?.over && <ScoreTable s={s2} />}
    </section>
  );
}
