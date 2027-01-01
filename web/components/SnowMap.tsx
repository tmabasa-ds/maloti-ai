"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { HOME, Range3D, type Camera, type Ground } from "./Range3D";
import { Block } from "./Ui";
import { count } from "@/lib/format";
import { G, STEEP } from "@/lib/range";
import { inSeason, MAP_BRANCH, sastDay } from "@/lib/season";
import map from "@/data/map.json";

type Lead = "1" | "2" | "3";
type Done = { said_km2: number; right: number; found: number };
type Ahead = { places: { right: number; caught: number }; squares: { right: number; found: number }; removed: { noaa: number; satellite: number }; range: { noaa: number[]; satellite: number[] } };
const DAYS = map.days as (Done & { date: string; seen_km2: number; ahead?: Partial<Record<Lead, Done>> })[];
const LONGER = map.ahead as Partial<Record<Lead, Ahead>>;
/** How many days ahead the map can be shown: one, and the longer leads that passed their test. */
const LEADS = ["1", ...Object.keys(LONGER).sort()] as Lead[];
const WORD = { "1": "One day", "2": "Two days", "3": "Three days" } as const;
const FIRST_SHOWN = map.shown;
const day = (iso: string, long = true) => new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: long ? "long" : "short", year: "numeric", timeZone: "UTC" });
const whole = (v: number) => `${Math.round(100 * v)}%`;
const chance = (v: number) => (v < 0.01 ? "under 1%" : v > 0.99 ? "over 99%" : whole(v));

/** The numbers inside a picture, exactly as they were written: no colour management. Red is the chance, green the snow the satellite saw, blue its clouds. */
async function read(url: string): Promise<Uint8Array> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(String(r.status));
  const b = await createImageBitmap(await r.blob(), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
  const cv = document.createElement("canvas");
  cv.width = G.nx; cv.height = G.ny;
  const ctx = cv.getContext("2d", { willReadFrequently: true })!;
  ctx.drawImage(b, 0, 0);
  const d = ctx.getImageData(0, 0, G.nx, G.ny).data, out = new Uint8Array(G.nx * G.ny * 3);
  for (let i = 0; i < G.nx * G.ny; i++) for (let c = 0; c < 3; c++) out[3 * i + c] = d[4 * i + c]!;
  return out;
}

const NAMES = { maloti: "Maloti", noaa: "NOAA with the terrain", ecmwf: "ECMWF with the terrain", satellite: "Satellites alone" } as const;
type Tomorrow = { schema: string; for: string; said_km2: number; ahead?: { for: string; lead: number; said_km2: number }[] };

function Leads() {
  const one: Ahead = { places: map.calls.maloti, squares: map.squares, removed: map.removed, range: map.range };
  const rows = LEADS.map((n) => [n, n === "1" ? one : LONGER[n]!] as const);
  const gain = (a: Ahead, r: "noaa" | "satellite") => `${whole(a.removed[r])} (${whole(a.range[r][0]!)} to ${whole(a.range[r][1]!)})`;
  return (
    <Block title="One, two and three days ahead" note="The same places, winters and satellite. Each forecast uses only the weather run and satellite images available that many days before the morning.">
      <div className="scroll">
        <table className="tight">
          <thead><tr><th>Ahead</th><th className="num">Snowy mornings found</th><th className="num">Right when it said snow</th><th className="num">Less error than NOAA with the terrain</th><th className="num">Less error than satellites alone</th></tr></thead>
          <tbody>{rows.map(([n, a]) => <tr key={n}><td style={{ whiteSpace: "nowrap" }}>{WORD[n]}</td><td className="num">{whole(a.places.caught)}</td><td className="num">{whole(a.places.right)}</td><td className="num">{gain(a, "noaa")}</td><td className="num">{gain(a, "satellite")}</td></tr>)}</tbody>
        </table>
      </div>
      <p className="sub" style={{ marginTop: 20 }}>Of the white 500 m squares, the map found {rows.map(([n, a], i) => `${i ? (i === rows.length - 1 ? " and " : ", ") : ""}${whole(a.squares.found)} ${WORD[n].toLowerCase()} ahead`).join("")}. Much of the lead over NOAA comes from knowing what snow already lies on the ground. For snow that has yet to fall, the two are about level at two and three days.</p>
    </Block>
  );
}

function Scores() {
  return (
    <Block title="How well it holds between the sites" note={`The model learned at 97 sites. It was then asked about ${count(map.places)} places at least 6 km from any of them, on ${count(map.mornings)} clear place-mornings in the winters of 2025 and 2026, and judged by Sentinel-2.`}>
      <div className="scroll">
        <table className="tight">
          <thead><tr><th>Forecast</th><th className="num">Snowy mornings found</th><th className="num">Right when it said snow</th><th className="num">Error Maloti removes</th></tr></thead>
          <tbody>
            {(Object.keys(NAMES) as (keyof typeof NAMES)[]).map((n) => (
              <tr key={n}><td>{NAMES[n]}</td><td className="num">{whole(map.calls[n].caught)}</td><td className="num">{whole(map.calls[n].right)}</td>
                <td className="num">{n === "maloti" ? "" : `${whole(map.removed[n])} (${whole(map.range[n][0]!)} to ${whole(map.range[n][1]!)})`}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="sub" style={{ marginTop: 20 }}>Saying snow means a chance of 50% or more that at least 5% of the ground within 3 km is white. Brackets hold the 95% range. Much of the lead over the two weather agencies comes from the satellite images of the day before, which their forecasts do not use here. On the 500 m squares of the map, ground given 50% or more was white {whole(map.squares.right)} of the time, and that was {whole(map.squares.found)} of all the white ground.</p>
    </Block>
  );
}

export function SnowMap() {
  const [ground, setGround] = useState<Ground | null>(null);
  const [failed, setFailed] = useState(false);
  const [date, setDate] = useState(FIRST_SHOWN);
  const [lead, setLead] = useState<Lead>("1");
  const [snow, setSnow] = useState<Uint8Array | null>(null);
  const [side, setSide] = useState<"forecast" | "seen">("forecast");
  const [pick, setPick] = useState<[number, number] | null>(null);
  const [tomorrow, setTomorrow] = useState<Tomorrow | null>(null);
  const camera = useRef<Camera>({ ...HOME }), painters = useRef(new Set<() => void>());
  const held = useRef(new Map<string, Uint8Array>());

  useEffect(() => {
    let gone = false;
    if (!document.createElement("canvas").getContext("webgl2")) { setFailed(true); return; }
    Promise.all([fetch("/map/height.bin").then((r) => r.arrayBuffer()), fetch("/map/relief.webp").then((r) => r.blob()).then((b) => createImageBitmap(b))])
      .then(([h, relief]) => { if (!gone) setGround({ height: new Uint16Array(h), relief }); }).catch(() => { if (!gone) setFailed(true); });
    return () => { gone = true; };
  }, []);
  useEffect(() => {
    const now = new Date();
    if (!inSeason(now)) return;
    fetch(`${MAP_BRANCH}/latest.json`).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((t: Tomorrow) => { if (t.schema === "maloti.map-live/1" && t.for >= sastDay(now)) { setTomorrow(t); setDate(t.for); setSide("forecast"); } }).catch(() => {});
  }, []);
  useEffect(() => {
    let gone = false;
    const past = DAYS.some((d) => d.date === date), n = past ? lead : String(tomorrow?.ahead?.find((t) => t.for === date)?.lead ?? 1), name = n === "1" ? date : `${date}-${n}`;
    const have = held.current.get(name);
    if (have) { setSnow(have); return; }
    read(past ? `/map/${name}.png` : `${MAP_BRANCH}/days/${name}.png`).then((v) => { held.current.set(name, v); if (!gone) setSnow(v); }).catch(() => { if (!gone) setFailed(true); });
    return () => { gone = true; };
  }, [date, lead, tomorrow]);

  const turn = useCallback((f: (c: Camera) => void) => { f(camera.current); painters.current.forEach((p) => p()); }, []);
  const zoom = (by: number) => turn((c) => { c.zoom = Math.max(1, Math.min(7, c.zoom * by)); if (pick && by > 1 && c.zoom > 1) { c.x = (pick[0] / G.nx) * 2 - 1; c.y = (G.ny / 2 - pick[1]) / (G.nx / 2); } if (c.zoom === 1) { c.x = HOME.x; c.y = HOME.y; } });
  const past = DAYS.find((d) => d.date === date), comes = tomorrow ? [{ for: tomorrow.for, lead: 1, said_km2: tomorrow.said_km2 }, ...(tomorrow.ahead ?? [])] : [];
  const next = comes.find((t) => t.for === date);
  const said = (lead === "1" ? past : past?.ahead?.[lead])?.said_km2 ?? next?.said_km2 ?? 0;
  const here = useMemo(() => {
    if (!pick || !snow || !ground) return null;
    const k = Math.floor(pick[1]) * G.nx + Math.floor(pick[0]), v = snow.subarray(3 * k, 3 * k + 3);
    return { height: ground.height[k]!, chance: v[0]! / 255, seen: v[2]! > 127 ? "cloud" : v[1]! > 127 ? "snow" : "no snow" };
  }, [pick, snow, ground]);
  const winters = [...new Set(DAYS.map((d) => d.date.slice(0, 4)))];

  return (
    <section className="section snowmap">
      <div className="snowmap-days">
        {tomorrow && <div><span>Next</span>{comes.map((t) => <button key={t.for} type="button" aria-pressed={t.for === date} onClick={() => setDate(t.for)}>{day(t.for)}</button>)}</div>}
        {winters.map((w) => (
          <div key={w} role="group" aria-label={`Winter of ${w}`}>
            <span>{w}</span>
            {DAYS.filter((d) => d.date.startsWith(w)).map((d) => (
              <button key={d.date} type="button" aria-pressed={d.date === date} onClick={() => setDate(d.date)}>{day(d.date, false).replace(/ \d{4}$/, "")}</button>
            ))}
          </div>
        ))}
      </div>
      {past && LEADS.length > 1 && <div className="snowmap-lead" role="group" aria-label="How far ahead">
        <span>Forecast made from data</span>
        {LEADS.map((n) => <button key={n} type="button" aria-pressed={n === lead} onClick={() => setLead(n)}>{WORD[n]} before</button>)}
      </div>}
      {past && <div className="snowmap-side" role="group" aria-label="Which map to show">
        <button type="button" aria-pressed={side === "forecast"} onClick={() => setSide("forecast")}>Forecast</button>
        <button type="button" aria-pressed={side === "seen"} onClick={() => setSide("seen")}>Seen by satellite</button>
      </div>}
      <div className={`snowmap-pair ${past ? `show-${side}` : "only"}`}>
        {failed ? <p className="sub">The map needs a browser with WebGL 2 and could not be drawn here.</p> : (past ? ["forecast", "seen"] as const : ["forecast"] as const).map((k) => (
          <figure key={k} className={k}>
            <div className="snowmap-frame">
              {ground && snow && <Range3D ground={ground} snow={snow} seen={k === "seen"} camera={camera} painters={painters} pick={pick} onPick={setPick}
                label={k === "forecast" ? `Forecast chance of snow on the ground, ${day(date)}` : `Snow seen by Sentinel-2, ${day(date)}`} />}
            </div>
            <figcaption>
              <strong>{k === "forecast" ? `Forecast for ${day(date)}` : `Seen on ${day(date)}`}</strong>
              <span>{k === "forecast" ? <>{past ? `From data up to ${lead === "1" ? "the day" : `${WORD[lead].toLowerCase()}`} before.` : next && next.lead > 1 ? `Made ${WORD[String(next.lead) as Lead].toLowerCase()} before.` : "Made the day before."} Expected snow area: {count(said)}&nbsp;km².</> : <>Sentinel-2, about 10 in the morning. Snow area: {count(past?.seen_km2 ?? 0)}&nbsp;km². <i className="snowmap-cloud" />Cloud.</>}</span>
            </figcaption>
          </figure>
        ))}
        {!failed && <div className="snowmap-tools">
          <button type="button" onClick={() => zoom(1.5)} aria-label="Zoom in">+</button>
          <button type="button" onClick={() => zoom(1 / 1.5)} aria-label="Zoom out">{"\u2212"}</button>
          <button type="button" onClick={() => turn((c) => Object.assign(c, HOME))}>Reset</button>
        </div>}
      </div>
      <div className="snowmap-foot">
        <div className="snowmap-key"><span>Chance of snow</span><i /><span>0%</span><span>100%</span></div>
        <p aria-live="polite">{here ? <>At {count(here.height)} m: forecast chance <b>{chance(here.chance)}</b>, {past ? <>satellite saw <b>{here.seen}</b></> : "for that morning"}.</> : <>Drag to turn. Tap or click anywhere to read the chance at that spot.</>}</p>
      </div>
      <Block title="How to read it">
        <p className="sub">White is a high chance of snow lying on that ground at the given morning. Each square is 500 m wide. The forecast uses the weather forecast, the terrain, and what satellites saw of each square before it was made. It covers ground above 1,800 m. Heights are drawn {STEEP} times steeper than life. The expected snow area adds up the chances, and in the biggest storms it has come out low, more so two and three days ahead.</p>
        <p className="sub" style={{ marginTop: 14 }}>The {DAYS.length} mornings are all those of 2025 and 2026 on which Sentinel-2 saw at least 90% of the high ground, with snow on 200 km² or more. Their forecasts were worked out afterwards, using only data from one, two or three days before each morning. From May 2027 maps of the next three mornings appear here every afternoon.</p>
      </Block>
      <Scores />
      {LEADS.length > 1 && <Leads />}
    </section>
  );
}
