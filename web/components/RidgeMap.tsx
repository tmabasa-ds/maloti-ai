"use client";

import { useEffect, useRef } from "react";
import { REGION } from "@/lib/dem";
import type { Site } from "@/lib/types";
import { LESOTHO } from "@/lib/border";

const D = REGION;
const LANDMARKS = [
  { name: "Thabana Ntlenyana", lat: -29.467, lon: 29.267 },
  { name: "The Amphitheatre", lat: -28.75, lon: 28.9 },
];
const COUNTRIES = [
  { name: "Lesotho", lat: -30.05, lon: 28.05 },
  { name: "South Africa", lat: -28.55, lon: 29.55 },
];

/**
 * The Maloti-Drakensberg as a ridgeline map: each line is an east-west
 * elevation profile from SRTM, stacked north to south. Sites sit on the surface at their coordinates.
 */
export function RidgeMap({ sites, max }: { sites: Site[]; /** The value that gives the largest dot. Left out, the largest value here. */ max?: number }) {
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
        ctx.beginPath();
        ctx.moveTo(0, base + 2);
        for (const [x, y] of pts) ctx.lineTo(x, y);
        ctx.lineTo(w, base + 2);
        ctx.closePath();
        ctx.fillStyle = "#030b17";
        ctx.fill();
        for (let i = 1; i < pts.length; i++) {
          const [x0, y0, e0] = pts[i - 1]!, [x1, y1, e1] = pts[i]!;
          const e = (e0 + e1) / 2;
          const t = Math.max(0, Math.min(1, (e - lo) / (hi - lo)));
          ctx.strokeStyle = e > 3050 ? `rgba(246,242,238,${0.75})` : `rgba(${150 + t * 80},${178 + t * 50},${206 + t * 30},${0.06 + Math.pow(t, 1.6) * 0.75})`;
          ctx.lineWidth = e > 3050 ? 1.1 : 0.8;
          ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
        }
      }
      // the border, draped over the surface
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.strokeStyle = "rgba(255,138,92,.85)";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      for (let i = 0; i <= LESOTHO.length; i++) {
        const [lon0, lat0] = LESOTHO[i % LESOTHO.length]!, [lon1, lat1] = LESOTHO[(i + 1) % LESOTHO.length]!;
        const n = i === LESOTHO.length ? 1 : Math.max(1, Math.ceil(Math.hypot(lon1 - lon0, lat1 - lat0) / 0.01));
        for (let k = 0; k < n; k++) {
          const lon = lon0 + ((lon1 - lon0) * k) / n, lat = lat0 + ((lat1 - lat0) * k) / n;
          const x = X(lon), y = Yb(lat) - lift(at(lat, lon));
          if (i === 0 && k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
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
      const top = max ?? Math.max(1, ...sites.map((s) => s.development_events ?? 0));
      ctx.font = `500 11px ${sans}`;
      const few = sites.length <= 30; // names and stems only fit on a sparse map
      const labels: { x: number; y: number; id: string }[] = [];
      for (const s of sites) {
        const x = X(s.longitude), y0 = Yb(s.latitude) - lift(at(s.latitude, s.longitude)), y1 = y0 - 22;
        const k = Math.sqrt((s.development_events ?? 0) / top);
        ctx.strokeStyle = "rgba(242,184,160,.8)"; ctx.lineWidth = 1;
        if (few) { ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke(); }
        ctx.fillStyle = "#f2b8a0";
        ctx.beginPath(); ctx.arc(x, y0, (few ? 2.5 : 1.5) + k * 3, 0, 7); ctx.fill();
        labels.push({ x, y: y1 - 8, id: s.site_id });
      }
      ctx.fillStyle = "#eef2f6"; ctx.textAlign = "left";
      if (few) for (const l of labels) {
        const tw = ctx.measureText(l.id).width;
        if (free(l.x - tw / 2, l.y, tw)) ctx.fillText(l.id, l.x - tw / 2, l.y);
      }
      for (const l of LANDMARKS) {
        const x = X(l.lon), y = Yb(l.lat) - lift(at(l.lat, l.lon));
        ctx.fillStyle = "rgba(238,242,246,.55)";
        ctx.beginPath(); ctx.arc(x, y, 1.6, 0, 7); ctx.fill();
        ctx.font = `400 15px ${serif}`;
        const tw = ctx.measureText(l.name).width, right = x > w * 0.6, lx = right ? x - 8 - tw : x + 8;
        ctx.textAlign = "left";
        if (free(lx, y + 12, tw)) ctx.fillText(l.name, lx, y + 12);
      }
      ctx.font = `600 ${Math.round(Math.max(15, Math.min(22, w / 48)))}px ${serif}`;
      ctx.fillStyle = "rgba(255,170,140,.9)";
      for (const c of COUNTRIES) {
        const x = X(c.lon), y = Yb(c.lat) - lift(at(c.lat, c.lon)) - 10;
        const tw = ctx.measureText(c.name).width, lx = Math.max(6, Math.min(w - tw - 6, x - tw / 2));
        if (free(lx, y, tw)) ctx.fillText(c.name, lx, y);
      }

    };
    const ro = new ResizeObserver(draw);
    fetch(D.file).then((r) => r.arrayBuffer()).then((b) => { if (dead) return; dem = new Uint16Array(b); ro.observe(cv); draw(); }).catch(() => {});
    return () => { dead = true; ro.disconnect(); };
  }, [sites, max]);
  return <canvas ref={ref} className="ridgemap" role="img" aria-label={`Ridgeline map of the Maloti-Drakensberg, with the Lesotho and South Africa border and ${sites.length} sampling sites`} />;
}
