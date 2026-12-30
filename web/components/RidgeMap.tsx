"use client";

import { useEffect, useRef } from "react";
import { REGION } from "@/lib/dem";
import type { Site } from "@/lib/types";
import { LESOTHO, country } from "@/lib/border";

const D = REGION;
/** The name, its line and its marker all stay inside the place's own country, in that country's colour. */
const LANDMARKS = [
  { name: "The Amphitheatre", lat: -28.752, lon: 28.894 },
  { name: "Thabana Ntlenyana", lat: -29.467, lon: 29.267 },
  { name: "Afriski", lat: -28.823, lon: 28.728 },
];
/** A site's state on a chance map: how likely snow was said to be, or what a satellite saw. */
export type Mark = "likely" | "possible" | "unlikely" | "hidden";
const MARKS: Record<Mark, { r: number; fill: string | null; glow?: boolean }> = {
  likely: { r: 4.6, fill: "#ffffff", glow: true },
  possible: { r: 3.6, fill: "#7fb8f0" },
  unlikely: { r: 1.8, fill: "#66788f" },
  hidden: { r: 3, fill: null },
};
let relief: Promise<ArrayBuffer> | null = null;
/** Lesotho is drawn warm and South Africa cool: the lines, the dots and the name. */
const LOOK = {
  Lesotho: { low: [214, 128, 104], high: [255, 214, 192], floor: 0.2, dot: "#ffb596", name: "#ffb596" },
  "South Africa": { low: [92, 142, 196], high: [206, 230, 252], floor: 0.2, dot: "#a9d4ff", name: "#a9d4ff" },
} as const;
const COUNTRIES = [
  { name: "Lesotho", lat: -30.05, lon: 28.05 },
  { name: "South Africa", lat: -28.55, lon: 29.55 },
] as const;

/** Where a line of latitude crosses the border, west to east. Inside Lesotho after an odd number of them. */
function crossings(lat: number): number[] {
  const out: number[] = [];
  for (let i = 0, j = LESOTHO.length - 1; i < LESOTHO.length; j = i++) {
    const [xi, yi] = LESOTHO[i]!, [xj, yj] = LESOTHO[j]!;
    if (yi > lat !== yj > lat) out.push(((xj - xi) * (lat - yi)) / (yj - yi) + xi);
  }
  return out.sort((a, b) => a - b);
}
const inLesotho = (cross: number[], lon: number) => cross.filter((c) => c < lon).length % 2 === 1;

/**
 * The Maloti-Drakensberg as a ridgeline map: each line is an east-west
 * elevation profile from SRTM, stacked north to south. Sites sit on the surface at their coordinates.
 */
export function RidgeMap({ sites, marks: states }: { sites: Site[]; /** Draw each site by its state instead of by how often it is snowy. */ marks?: Map<string, Mark> }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    let dem: Uint16Array | null = null, dead = false;
    const draw = () => {
      if (!dem || dead) return;
      const dpr = Math.min(devicePixelRatio || 1, 2);
      const w = cv.clientWidth, h = cv.clientHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const amp = h * 0.1, padT = amp * 1.3, mapH = h - padT - 8;
      const lo = 1000, hi = 3480;
      const X = (lon: number) => ((lon - D.west) / (D.east - D.west)) * w;
      const Yb = (lat: number) => padT + ((D.north - lat) / (D.north - D.south)) * mapH;
      const lift = (e: number) => (Math.max(0, e - lo) / (hi - lo)) * amp;
      const at = (lat: number, lon: number) => {
        const i = Math.round(((lon - D.west) / (D.east - D.west)) * (D.w - 1));
        const j = Math.round(((D.north - lat) / (D.north - D.south)) * (D.h - 1));
        return dem![Math.max(0, Math.min(D.h - 1, j)) * D.w + Math.max(0, Math.min(D.w - 1, i))]!;
      };
      const rows = Math.round(Math.min(96, Math.max(52, h / 8.5)));
      const stepX = Math.max(2, w / 260);
      for (let r = 0; r < rows; r++) {
        const lat = D.north - ((r + 0.5) / rows) * (D.north - D.south);
        const base = Yb(lat);
        const pts: [number, number, number][] = [];
        for (let x = 0; x <= w + stepX; x += stepX) {
          const lon = D.west + (Math.min(x, w) / w) * (D.east - D.west);
          const e = at(lat, lon);
          pts.push([Math.min(x, w), base - lift(e), e]);
        }
        const cross = crossings(lat);
        const side = (x: number) => LOOK[inLesotho(cross, D.west + (x / w) * (D.east - D.west)) ? "Lesotho" : "South Africa"];
        // the ground hides the rows behind it
        ctx.beginPath();
        ctx.moveTo(0, base + 2);
        for (const [x, y] of pts) ctx.lineTo(x, y);
        ctx.lineTo(w, base + 2);
        ctx.closePath();
        ctx.fillStyle = "#041022";
        ctx.fill();
        for (let i = 1; i < pts.length; i++) {
          const [x0, y0, e0] = pts[i - 1]!, [x1, y1, e1] = pts[i]!;
          const e = (e0 + e1) / 2;
          const t = Math.max(0, Math.min(1, (e - lo) / (hi - lo)));
          const look = side((x0 + x1) / 2);
          const c = look.low.map((v, k) => Math.round(v + (look.high[k]! - v) * t));
          ctx.strokeStyle = `rgba(${c.join(",")},${look.floor + Math.pow(t, 1.6) * 0.8})`;
          ctx.lineWidth = e > 3050 ? 1.1 : 0.8;
          ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        }
      }
      // the border, draped over the surface
      ctx.save();
      ctx.lineJoin = "round";
      const border = new Path2D();
      for (let i = 0; i <= LESOTHO.length; i++) {
        const [lon0, lat0] = LESOTHO[i % LESOTHO.length]!, [lon1, lat1] = LESOTHO[(i + 1) % LESOTHO.length]!;
        const n = i === LESOTHO.length ? 1 : Math.max(1, Math.ceil(Math.hypot(lon1 - lon0, lat1 - lat0) / 0.01));
        for (let k = 0; k < n; k++) {
          const lon = lon0 + ((lon1 - lon0) * k) / n, lat = lat0 + ((lat1 - lat0) * k) / n;
          const x = X(lon), y = Yb(lat) - lift(at(lat, lon));
          if (i === 0 && k === 0) border.moveTo(x, y); else border.lineTo(x, y);
        }
      }
      ctx.fillStyle = "rgba(255,122,92,.12)"; ctx.fill(border);
      ctx.strokeStyle = "rgba(3,11,23,.85)"; ctx.lineWidth = 5; ctx.stroke(border);
      ctx.strokeStyle = "#ff7a5c"; ctx.lineWidth = 2; ctx.stroke(border);
      ctx.restore();
      const sans = getComputedStyle(document.body).fontFamily;
      const serif = getComputedStyle(document.documentElement).getPropertyValue("--font-display").trim() || "Georgia";
      ctx.textBaseline = "middle";
      const taken: [number, number, number, number][] = [];
      const free = (x: number, y: number, tw: number) => {
        const r: [number, number, number, number] = [x - 2, y - 8, x + tw + 2, y + 8];
        if (taken.some((t) => r[0] < t[2] && r[2] > t[0] && r[1] < t[3] && r[3] > t[1])) return false;
        taken.push(r);
        return true;
      };
      const top = Math.max(1, ...sites.map((s) => s.development_events ?? 0));
      ctx.font = `500 11px ${sans}`;
      const narrow = w < 560;
      const few = sites.length <= 30; // names and stems only fit on a sparse map
      const dots: [number, number, number][] = [];
      const labels: { x: number; y: number; id: string }[] = [];
      for (const s of sites) {
        const x = X(s.longitude), y0 = Yb(s.latitude) - lift(at(s.latitude, s.longitude)), y1 = y0 - 22;
        const k = Math.sqrt((s.development_events ?? 0) / top);
        ctx.strokeStyle = "rgba(242,184,160,.8)"; ctx.lineWidth = 1;
        if (few) { ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke(); }
        const state = states ? MARKS[states.get(s.site_id) ?? "hidden"] : null;
        const radius = state ? state.r * (narrow ? 0.72 : 1) : (few ? 2.5 : narrow ? 1.2 : 1.5) + k * (narrow ? 1.8 : 3);
        ctx.beginPath(); ctx.arc(x, y0, radius, 0, 7);
        if (state && !state.fill) {
          ctx.strokeStyle = "rgba(3,11,23,.9)"; ctx.lineWidth = 3.5; ctx.stroke();
          ctx.strokeStyle = "#c3cfdd"; ctx.lineWidth = 1.3; ctx.stroke();
        } else {
          if (state?.glow) { ctx.shadowColor = "rgba(190,225,255,.95)"; ctx.shadowBlur = 12 * dpr; }
          ctx.fillStyle = state ? state.fill! : LOOK[country(s.latitude, s.longitude)].dot;
          ctx.fill();
          ctx.shadowBlur = 0;
          ctx.strokeStyle = "rgba(3,11,23,.8)"; ctx.lineWidth = 1; ctx.stroke();
        }
        dots.push([x, y0, radius + 1]);
        labels.push({ x, y: y1 - 8, id: s.site_id });
      }
      ctx.fillStyle = "#eef2f6"; ctx.textAlign = "left";
      if (few) for (const l of labels) {
        const tw = ctx.measureText(l.id).width;
        if (free(l.x - tw / 2, l.y, tw)) ctx.fillText(l.id, l.x - tw / 2, l.y);
      }
      /** A name with a dark edge, so the lines behind it never cut through the letters. */
      const write = (text: string, x: number, y: number, colour: string) => {
        ctx.lineJoin = "round"; ctx.strokeStyle = "rgba(3,11,23,.95)"; ctx.lineWidth = 6;
        ctx.strokeText(text, x, y);
        ctx.fillStyle = colour; ctx.fillText(text, x, y);
      };
      ctx.textAlign = "left";
      ctx.font = `700 ${Math.round(Math.max(17, Math.min(26, w / 40)))}px ${serif}`;
      for (const c of COUNTRIES) {
        const x = X(c.lon), y = Yb(c.lat) - lift(at(c.lat, c.lon)) - 10;
        const tw = ctx.measureText(c.name).width;
        const lx = Math.max(6, Math.min(w - tw - 6, x - tw / 2));
        taken.push([lx - 8, y - 16, lx + tw + 8, y + 16]);
        write(c.name, lx, y, LOOK[c.name].name);
      }
      ctx.font = `700 ${narrow ? 13 : 17}px ${serif}`;
      const high = narrow ? 8 : 11, m = narrow ? 4.5 : 6;
      const marks = LANDMARKS.map((l) => ({ ...l, x: X(l.lon), y: Yb(l.lat) - lift(at(l.lat, l.lon)), home: country(l.lat, l.lon) }));
      for (const l of marks) taken.push([l.x - m - 3, l.y - 2 * m - 3, l.x + m + 3, l.y + 4]);
      for (const l of marks) {
        const tw = ctx.measureText(l.name).width;
        const own = (x: number, y: number) => ctx.isPointInPath(border, x * dpr, y * dpr) === (l.home === "Lesotho");
        // the nearest clear spot in the same country, for the name and for the line that leads to it
        let best: { lx: number; ly: number; ex: number; ey: number; cost: number } | null = null;
        for (let ly = high + 4; ly < h - high; ly += 5) for (let lx = 6; lx < w - tw - 6; lx += 6) {
          const box = [lx - 6, ly - high, lx + tw + 6, ly + high] as const;
          if (taken.some((t) => box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1])) continue;
          const ex = Math.max(lx, Math.min(l.x, lx + tw)), ey = l.y < ly ? ly - high : ly + high;
          const far = Math.hypot(ex - l.x, ey - l.y);
          if (far < 16) continue;
          let cost = far;
          for (const [dx, dy, dr] of dots) if (dx + dr > box[0] && dx - dr < box[2] && dy + dr > box[1] && dy - dr < box[3]) cost += narrow ? 14 : 60;
          if (best && cost >= best.cost) continue;
          let inside = true;
          for (let k = 0; inside && k <= 12; k++) inside = own(box[0] + ((box[2] - box[0]) * k) / 12, box[1]) && own(box[0] + ((box[2] - box[0]) * k) / 12, box[3]);
          for (let k = 2; inside && k <= 12; k++) inside = own(l.x + ((ex - l.x) * k) / 12, l.y - m + ((ey - l.y + m) * k) / 12);
          if (inside) best = { lx, ly, ex, ey, cost };
        }
        const colour = LOOK[l.home].high.join(",");
        if (best) {
          for (const [c, width] of [["rgba(3,11,23,.9)", 4], [`rgb(${colour})`, 1.4]] as const) {
            ctx.strokeStyle = c; ctx.lineWidth = width;
            ctx.beginPath(); ctx.moveTo(l.x, l.y - m); ctx.lineTo(best.ex, best.ey); ctx.stroke();
          }
          write(l.name, best.lx, best.ly, `rgb(${colour})`);
          taken.push([best.lx - 6, best.ly - high, best.lx + tw + 6, best.ly + high]);
        }
        // the marker stands on its place
        ctx.beginPath(); ctx.moveTo(l.x, l.y - 2 * m); ctx.lineTo(l.x + m, l.y); ctx.lineTo(l.x - m, l.y); ctx.closePath();
        ctx.strokeStyle = "rgba(3,11,23,.9)"; ctx.lineWidth = 3; ctx.stroke();
        ctx.fillStyle = `rgb(${colour})`; ctx.fill();
      }
    };
    const ro = new ResizeObserver(draw);
    (relief ??= fetch(D.file).then((r) => r.arrayBuffer())).then((b) => { if (dead) return; dem = new Uint16Array(b); ro.observe(cv); draw(); }).catch(() => { relief = null; });
    return () => { dead = true; ro.disconnect(); };
  }, [sites, states]);
  return <canvas ref={ref} className="ridgemap" role="img" aria-label={`Ridgeline map of the Maloti-Drakensberg, with the Lesotho and South Africa border and ${sites.length} sampling sites`} />;
}
