"use client";

import { useEffect, useRef } from "react";
import { REGION } from "@/lib/dem";
import type { Site } from "@/lib/types";

const D = REGION;

/** Small deterministic value noise, so the cloud you see is the cloud that decides each site. */
function makeNoise(seed: number) {
  const N = 64, g = new Float32Array(N * N);
  let s = seed * 9301 + 49297;
  for (let i = 0; i < g.length; i++) { s = (s * 9301 + 49297) % 233280; g[i] = s / 233280; }
  const at = (x: number, y: number) => g[((y % N) + N) % N * N + (((x % N) + N) % N)]!;
  const sm = (t: number) => t * t * (3 - 2 * t);
  const v = (x: number, y: number) => {
    const xi = Math.floor(x), yi = Math.floor(y), fx = sm(x - xi), fy = sm(y - yi);
    const a = at(xi, yi), b = at(xi + 1, yi), c = at(xi, yi + 1), d = at(xi + 1, yi + 1);
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy;
  };
  return (x: number, y: number) => v(x * 6, y * 6) * 0.5 + v(x * 13 + 13, y * 13 + 7) * 0.32 + v(x * 27 + 3, y * 27 + 29) * 0.18;
}

/**
 * Shaded relief of the Maloti-Drakensberg from SRTM, with the morning satellite pass sweeping
 * north to south. Cloud drifts over the map; a site counts only if the ground under it is clear.
 * Illustrative of how scoring works, not a record of real passes.
 */
export function Orbit({ sites, clear }: { sites: Site[]; clear: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const readout = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let dead = false, raf = 0, visible = false, w = 0, h = 0, dpr = 1, t0 = 0;
    let relief: HTMLCanvasElement | null = null;
    const cloudCv = document.createElement("canvas");
    const CW = 120, CH = Math.round((CW * D.kmY) / D.kmX);
    cloudCv.width = CW; cloudCv.height = CH;
    const cctx = cloudCv.getContext("2d")!;
    let day = -1, noise = makeNoise(1), thr = 0.5;
    const pos = sites.filter((s) => s.latitude <= D.north && s.latitude >= D.south && s.longitude >= D.west && s.longitude <= D.east).map((s) => ({ id: s.site_id, u: (s.longitude - D.west) / (D.east - D.west), v: (D.north - s.latitude) / (D.north - D.south) }));

    const buildRelief = (dem: Uint16Array) => {
      const c = document.createElement("canvas");
      c.width = D.w; c.height = D.h;
      const x2 = c.getContext("2d")!, img = x2.createImageData(D.w, D.h);
      const cell = (D.kmX * 1000) / D.w, Z = 2.2;
      const az = (315 * Math.PI) / 180, alt = (38 * Math.PI) / 180;
      const lx = Math.sin(az) * Math.cos(alt), ly = -Math.cos(az) * Math.cos(alt), lz = Math.sin(alt);
      const E = (i: number, j: number) => dem[Math.max(0, Math.min(D.h - 1, j)) * D.w + Math.max(0, Math.min(D.w - 1, i))]!;
      for (let j = 0; j < D.h; j++) for (let i = 0; i < D.w; i++) {
        const dx = ((E(i + 1, j) - E(i - 1, j)) * Z) / (2 * cell), dy = ((E(i, j + 1) - E(i, j - 1)) * Z) / (2 * cell);
        const n = Math.hypot(dx, dy, 1);
        const sh = Math.max(0, (-dx * lx + dy * ly + lz) / n);
        const e = E(i, j), t = Math.max(0, Math.min(1, (e - 1000) / 2400));
        const k = (j * D.w + i) * 4, s = Math.pow(sh, 1.4);
        const base = 0.25 + t * 0.75;
        img.data[k] = 5 + s * 120 * base + t * 30;
        img.data[k + 1] = 13 + s * 142 * base + t * 32;
        img.data[k + 2] = 26 + s * 170 * base + t * 32;
        img.data[k + 3] = 255;
      }
      x2.putImageData(img, 0, 0);
      return c;
    };

    const newDay = (d: number) => {
      day = d;
      noise = makeNoise(d * 7 + 3);
      // Pick the cloud threshold so the share of clear sites matches the record's clear share on average.
      const vals: number[] = [];
      for (let y = 0; y < 40; y++) for (let x = 0; x < 40; x++) vals.push(noise(x / 40, y / 40));
      vals.sort((a, b) => a - b);
      thr = vals[Math.floor(vals.length * clear)]!;
      const im = cctx.createImageData(CW, CH);
      for (let y = 0; y < CH; y++) for (let x = 0; x < CW; x++) {
        const n = noise(x / CW, y / CH), a = Math.max(0, Math.min(1, (n - thr) / 0.12));
        const k = (y * CW + x) * 4;
        im.data[k] = 200; im.data[k + 1] = 214; im.data[k + 2] = 232; im.data[k + 3] = a * a * 105;
      }
      cctx.putImageData(im, 0, 0);
    };

    const resize = () => {
      dpr = Math.min(devicePixelRatio || 1, 2);
      w = cv.clientWidth; h = cv.clientHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    };

    const CYCLE = 7.5, SWEEP = 4.6;
    const frame = (time: number) => {
      if (dead) return;
      if (!t0) t0 = time;
      const el = still ? CYCLE * 0.9 : (time - t0) / 1000;
      const d = Math.floor(el / CYCLE), p = (el % CYCLE) / SWEEP;
      if (d !== day) newDay(d);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (relief) { ctx.imageSmoothingQuality = "high"; ctx.drawImage(relief, 0, 0, w, h); }
      const fade = Math.min(1, (el % CYCLE) / 0.6) * Math.min(1, (CYCLE - (el % CYCLE)) / 0.6);
      ctx.globalAlpha = still ? 1 : fade;
      ctx.filter = "blur(5px)";
      ctx.drawImage(cloudCv, 0, 0, w, h);
      ctx.filter = "none";
      ctx.globalAlpha = 1;
      // Swath edge: the pass runs a little west of south.
      const tilt = Math.tan((9 * Math.PI) / 180);
      const sy = Math.min(1.15, p) * (h * 1.15) - h * 0.05;
      const edge = (x: number) => sy + (x - w / 2) * tilt;
      if (p < 1.1) {
        const g = ctx.createLinearGradient(0, sy - h * 0.16, 0, sy);
        g.addColorStop(0, "rgba(188,214,238,0)"); g.addColorStop(1, "rgba(188,214,238,.16)");
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.moveTo(0, edge(0) - h * 0.16); ctx.lineTo(w, edge(w) - h * 0.16); ctx.lineTo(w, edge(w)); ctx.lineTo(0, edge(0)); ctx.fill();
        ctx.strokeStyle = "rgba(214,232,248,.85)"; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.moveTo(0, edge(0)); ctx.lineTo(w, edge(w)); ctx.stroke();
      }
      let seen = 0, ok = 0;
      for (const s of pos) {
        const x = s.u * w, y = s.v * h, passed = still || y < edge(x);
        const cloudy = noise(s.u, s.v) > thr;
        if (!passed) {
          ctx.fillStyle = "rgba(238,242,246,.35)";
          ctx.beginPath(); ctx.arc(x, y, 2.2, 0, 7); ctx.fill();
          continue;
        }
        seen++;
        if (cloudy) {
          ctx.strokeStyle = "rgba(20,32,50,.9)"; ctx.lineWidth = 1.6;
          ctx.beginPath(); ctx.moveTo(x - 3.5, y - 3.5); ctx.lineTo(x + 3.5, y + 3.5); ctx.moveTo(x + 3.5, y - 3.5); ctx.lineTo(x - 3.5, y + 3.5); ctx.stroke();
        } else {
          ok++;
          const age = still ? 1 : Math.max(0, Math.min(1, ((y - edge(x)) / -h) * 4));
          ctx.fillStyle = "#f2b8a0";
          ctx.beginPath(); ctx.arc(x, y, 3.6, 0, 7); ctx.fill();
          if (age < 1) {
            ctx.strokeStyle = `rgba(242,184,160,${1 - age})`; ctx.lineWidth = 1.2;
            ctx.beginPath(); ctx.arc(x, y, 4 + age * 18, 0, 7); ctx.stroke();
          }
        }
      }
      if (readout.current) readout.current.textContent = `Morning pass ${d + 1}. ${ok} of ${seen || pos.length} sites on this map clear${seen < pos.length ? " so far" : ""}.`;
      if (!still && visible) raf = requestAnimationFrame(frame);
    };

    const ro = new ResizeObserver(() => { resize(); if (still || !visible) frame(performance.now()); });
    const io = new IntersectionObserver(([e]) => {
      visible = !!e?.isIntersecting;
      cancelAnimationFrame(raf);
      if (visible && relief) raf = requestAnimationFrame(frame);
    }, { rootMargin: "100px" });
    fetch(D.file).then((r) => r.arrayBuffer()).then((b) => {
      if (dead) return;
      relief = buildRelief(new Uint16Array(b));
      resize(); ro.observe(cv); io.observe(cv);
      frame(performance.now());
    }).catch(() => {});
    return () => { dead = true; cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); };
  }, [sites, clear]);
  return (
    <figure className="orbit">
      <canvas ref={ref} role="img" aria-label="Shaded relief of the Maloti-Drakensberg with the satellite's morning pass and cloud over the sampling sites" />
      <p ref={readout} className="orbit-readout" aria-live="off" />
      <figcaption>The Maloti-Drakensberg, shaded from real elevation data. The pass and the cloud are illustrative.</figcaption>
    </figure>
  );
}
