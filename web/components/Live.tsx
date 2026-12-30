"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { RidgeMap, type Mark } from "./RidgeMap";
import { Key, markOf } from "./StormReplay";
import { Block } from "./Ui";
import { pct } from "@/lib/format";
import { SITES } from "@/lib/practice";
import type { Interval } from "@/lib/types";

/** Written each afternoon by .github/workflows/live.yml to the branch `live` (scripts/live/summary.py). */
const REPO = "tmabasa-ds/maloti-ai";
const SOURCE = `https://raw.githubusercontent.com/${REPO}/live/latest.json`;
const MODELS = { maloti: "Maloti", noaa: "NOAA with the terrain", ecmwf: "ECMWF with the terrain", ecmwf_ens: "ECMWF's ensemble with the terrain", both: "NOAA and ECMWF averaged", satellite: "Satellites alone" } as const;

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
const short = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const clock = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Africa/Johannesburg" });
const chance = (v: number) => (v < 0.005 ? "under 1%" : `${Math.round(v * 100)}%`);

export function ScoreTable({ s }: { s: Judged }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Forecast</th><th className="num">Error Maloti removes</th><th className="num">Likely range</th></tr></thead>
        <tbody>
          {Object.entries(s.over ?? {}).map(([m, g]) => (
            <tr key={m}><td>{MODELS[m as keyof typeof MODELS] ?? m}</td><td className="num">{pct(g.removed)}</td><td className="num">{pct(g.range[0])} to {pct(g.range[1])}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** `replay` leads the page until the scored season starts, then follows the day's map. */
export function Live({ replay }: { replay: ReactNode }) {
  const [data, setData] = useState<Latest | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    fetch(SOURCE).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((d: Latest) => { if (d.schema !== "maloti.live-site/1") throw new Error("schema"); setData(d); })
      .catch(() => setFailed(true));
  }, []);
  const rows = useMemo(() => (data ? [...data.newest.sites].sort((a, b) => b.cover.maloti - a.cover.maloti) : []), [data]);
  const marks = useMemo(() => new Map<string, Mark>(rows.map((r) => [r.id, markOf(r.cover.maloti * 100)])), [rows]);
  if (failed) return <>{replay}<section className="section"><p className="sub">The newest outlook could not be loaded just now. The files are on <a className="textlink" href={`https://github.com/${REPO}/tree/live/outlooks`}>GitHub</a>.</p></section></>;
  if (!data) return <>{replay}<section className="section" aria-busy="true"><p className="sub">Loading the newest outlook.</p></section></>;
  const n = data.newest, height = new Map(SITES.map((s) => [s.site_id, s.elevation_m]));
  const scored = data.live.days > 0 ? data.live : null, s2 = scored?.cover?.sentinel2;
  const likely = rows.filter((r) => markOf(r.cover.maloti * 100) === "likely").length;
  return (
    <>
    {n.kind !== "live" && replay}
    <section className="section">
      <figure className="mapfig storm">
        <h2>The newest outlook</h2>
        <p className="storm-big"><strong>{likely} of {rows.length}</strong><span>sites where snow is likely on {day(n.for)}</span></p>
        <RidgeMap sites={SITES} marks={marks} />
        <Key items={[["likely", "Likely, 50% or more"], ["possible", "Possible, 10 to 49%"], ["unlikely", "Under 10%"]]} />
        <figcaption>
          Chance of snow on the ground, one dot for each of our {SITES.length} sites. Made {clock(n.made_at)} South African time.
          {n.kind === "rehearsal" && " Rehearsal: the model is built for May to September, so its summer chances are not meaningful yet."}
        </figcaption>
      </figure>
      <Block title="The highest chances" note={`Snow lying at the site that morning, and fresh snow in the day before it. ECMWF and NOAA are taught the same terrain. Only our model also sees satellite images. Forecasts from ${n.forecast_runs}${n.newest_image ? `, newest picture ${short(n.newest_image)}` : ", no picture yet"}.`}>
        <div className="scroll">
          <table>
            <thead><tr><th>Site</th><th className="num">Elevation</th><th className="num">On the ground: Maloti</th><th className="num">ECMWF</th><th className="num">NOAA</th><th className="num">Fresh snow: Maloti</th><th className="num">ECMWF</th></tr></thead>
            <tbody>
              {rows.slice(0, 8).map((r) => (
                <tr key={r.id}><td>{r.id}</td><td className="num">{Math.round(height.get(r.id) ?? 0)} m</td><td className="num">{chance(r.cover.maloti)}</td><td className="num">{chance(r.cover.ecmwf_ens)}</td><td className="num">{chance(r.cover.noaa)}</td><td className="num">{chance(r.fell.maloti)}</td><td className="num">{chance(r.fell.ecmwf)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>
      <Block title="Written down in time" note={<>Each file&apos;s fingerprint goes into a public log that nobody can backdate. The deadline is 22:00 South African time the evening before. <a className="textlink" href={`https://github.com/${REPO}/tree/live/outlooks`}>All files</a></>}>
        <div className="scroll">
          <table>
            <thead><tr><th>Morning</th><th>Logged (South African time)</th><th className="num">Highest chance: Maloti</th><th className="num">ECMWF</th></tr></thead>
            <tbody>
              {[...data.days].reverse().slice(0, 7).map((d) => (
                <tr key={d.for}><td>{short(d.for)}</td><td>{d.logged_at && d.url ? <a className="textlink" href={d.url}>{clock(d.logged_at)}</a> : "not logged"}{d.logged_at && !d.in_time ? ", too late to count" : ""}</td><td className="num">{chance(d.highest.maloti)}</td><td className="num">{chance(d.highest.ecmwf_ens)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>
      <Block title="The score so far" note={<>The rules were <a className="textlink" href={`https://github.com/${REPO}/blob/main/docs/LIVE_2027_DESIGN.md`}>written before the first chance was made</a>.</>}>
        {s2?.over ? (
          <>
            <ScoreTable s={s2} />
            <p className="sub" style={{ marginTop: 18 }}>Snow on the ground, judged by Sentinel-2 on {s2.mornings} clear site-mornings, {s2.snowy} of them snowy, over {scored!.days} days. {scored!.missed} days missed. Unfinished until 30 September 2027.</p>
          </>
        ) : (
          <p className="sub">Scoring starts on 1 May 2027. {data.published} rehearsal {data.published === 1 ? "day has" : "days have"} been published so far.</p>
        )}
      </Block>
    </section>
    {n.kind === "live" && replay}
    </>
  );
}
