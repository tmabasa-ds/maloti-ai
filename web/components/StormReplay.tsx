"use client";

import { useEffect, useMemo, useState } from "react";
import { RidgeMap, type Mark } from "./RidgeMap";
import raw from "@/data/storm.json";
import { SITES } from "@/lib/practice";

const storm = raw as { sites: string[]; days: { date: string; chance: number[]; seen: (0 | 1 | null)[] }[] };
const LIKELY = 50, POSSIBLE = 10;
const at = (iso: string, o: Intl.DateTimeFormatOptions) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { ...o, timeZone: "UTC" });
/** The morning the satellites first saw the whole storm: where the replay rests. */
const PEAK = Math.max(0, storm.days.findIndex((d) => d.date === "2024-09-22"));

export const markOf = (chance: number): Mark => (chance >= LIKELY ? "likely" : chance >= POSSIBLE ? "possible" : "unlikely");

export function Key({ items }: { items: [Mark, string][] }) {
  return <ul className="storm-key">{items.map(([m, label]) => <li key={m}><i className={`mk mk-${m}`} aria-hidden="true" />{label}</li>)}</ul>;
}

export function StormReplay() {
  const [i, setI] = useState(PEAK);
  const [saw, setSaw] = useState(false);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setI(0);
    setPlaying(true);
  }, []);
  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => (i === PEAK ? setPlaying(false) : setI(i + 1)), i === 0 ? 2200 : 1500);
    return () => clearTimeout(t);
  }, [playing, i]);

  const day = storm.days[i]!;
  const marks = useMemo(() => new Map<string, Mark>(storm.sites.map((id, k) => {
    const s = day.seen[k];
    return [id, saw ? (s === 1 ? "likely" : s === 0 ? "unlikely" : "hidden") : markOf(day.chance[k]!)];
  })), [day, saw]);
  const likely = day.chance.filter((c) => c >= LIKELY).length;
  const clear = day.seen.filter((s) => s !== null).length, snowy = day.seen.filter((s) => s === 1).length;
  const big = saw ? (clear ? `${snowy} of ${clear}` : "Cloud") : `${likely} of ${storm.sites.length}`;
  const line = saw ? (clear ? "sites in clear view had snow" : "over every site, so the satellites saw nothing") : "sites where we said snow was likely";
  const stop = () => setPlaying(false);

  return (
    <section className="storm" aria-labelledby="storm-h">
      <h2 id="storm-h">The storm of 21 September 2024</h2>
      <p className="storm-lede">A replay of the live program: the chances it gives the afternoon before, then what the satellites saw.</p>
      <div className="storm-bar">
        <div className="seg" role="group" aria-label="What the map shows">
          <button type="button" aria-pressed={!saw} onClick={() => { stop(); setSaw(false); }}>Our forecast</button>
          <button type="button" aria-pressed={saw} onClick={() => { stop(); setSaw(true); }}>What happened</button>
        </div>
        <button type="button" className="storm-play" onClick={() => { if (playing) return stop(); setSaw(false); setI(0); setPlaying(true); }}>{playing ? "Pause" : "Play the storm"}</button>
      </div>
      <p className="storm-big" aria-live={playing ? "off" : "polite"}><strong>{big}</strong><span>{line}, {at(day.date, { weekday: "long", day: "numeric", month: "long" })}</span></p>
      <RidgeMap sites={SITES} marks={marks} />
      {saw
        ? <Key items={[["likely", "Snow"], ["unlikely", "No snow"], ["hidden", "Under cloud"]]} />
        : <Key items={[["likely", "Likely, 50% or more"], ["possible", "Possible, 10 to 49%"], ["unlikely", "Under 10%"]]} />}
      <ol className="storm-days">
        {storm.days.map((d, k) => {
          const n = d.chance.filter((c) => c >= LIKELY).length;
          return (
            <li key={d.date}>
              <button type="button" aria-current={k === i ? "date" : undefined} aria-label={`${at(d.date, { day: "numeric", month: "long" })}: snow likely at ${n} sites`} onClick={() => { stop(); setI(k); }}>
                <span className="storm-col" aria-hidden="true"><i style={{ height: `${Math.max(3, (n / storm.sites.length) * 100)}%` }} /></span>
                <span aria-hidden="true">{at(d.date, { day: "numeric" })}</span>
              </button>
            </li>
          );
        })}
      </ol>
      <p className="storm-note">September 2024, one bar for each morning. The models had learned from winters up to 2022. &ldquo;What happened&rdquo; is Sentinel-2, or our MODIS snow reader where Sentinel-2 did not look.</p>
    </section>
  );
}
