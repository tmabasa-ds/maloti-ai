"use client";

import { useEffect, useMemo, useState } from "react";
import { RidgeMap } from "./RidgeMap";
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

export function Live() {
  const [data, setData] = useState<Latest | null>(null);
  const [failed, setFailed] = useState(false);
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
  if (failed) return <section className="section"><p className="sub">The newest outlook could not be loaded just now. The files are on <a className="textlink" href={`https://github.com/${REPO}/tree/live/outlooks`}>GitHub</a>.</p></section>;
  if (!data) return <section className="section" aria-busy="true"><p className="sub">Loading the newest outlook.</p></section>;
  const n = data.newest, height = new Map(SITES.map((s) => [s.site_id, s.elevation_m]));
  const scored = data.live.days > 0 ? data.live : null, s2 = scored?.cover?.sentinel2;
  return (
    <section className="section">
      <figure className="mapfig">
        <RidgeMap sites={dots} max={100} />
        <figcaption>
          Chance of snow on the ground on the morning of {day(n.for)}, one dot for each of our {SITES.length} sites. A larger dot is a higher chance. Made {clock(n.made_at)} South African time.
          {n.kind === "rehearsal" && " Rehearsal: the model is built for May to September, so its summer chances are not meaningful yet."}
        </figcaption>
      </figure>
      <Block title="The highest chances" note={`Snow lying at the site that morning, and fresh snow in the day before it. ECMWF and NOAA are taught the same terrain. Only our model also sees satellite images. Forecasts from ${n.forecast_runs}${n.newest_image ? `, newest picture ${short(n.newest_image)}` : ", no picture yet"}.`}>
        <div className="scroll">
          <table className="tight">
            <thead><tr><th>Snow on the ground</th><th className="num">Maloti</th><th className="num">ECMWF</th><th className="num">NOAA</th></tr></thead>
            <tbody>
              {rows.slice(0, 8).map((r) => (
                <tr key={r.id}><td>{r.id}, {Math.round(height.get(r.id) ?? 0)} m</td><td className="num">{chance(r.cover.maloti)}</td><td className="num">{chance(r.cover.ecmwf_ens)}</td><td className="num">{chance(r.cover.noaa)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="scroll" style={{ marginTop: 28 }}>
          <table className="tight">
            <thead><tr><th>Fresh snow</th><th className="num">Maloti</th><th className="num">ECMWF</th></tr></thead>
            <tbody>
              {rows.slice(0, 8).map((r) => (
                <tr key={r.id}><td>{r.id}, {Math.round(height.get(r.id) ?? 0)} m</td><td className="num">{chance(r.fell.maloti)}</td><td className="num">{chance(r.fell.ecmwf)}</td></tr>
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
  );
}
