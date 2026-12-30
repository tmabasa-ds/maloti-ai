"use client";

import { useEffect, useRef } from "react";

const SPRITE = 64;

/**
 * One clump of snow: a few crooked, branching ice arms of uneven length with soft rime at the
 * middle. No two alike, and none symmetrical, which is how falling snow looks.
 */
function clump(rnd: () => number) {
  const c = document.createElement("canvas");
  c.width = c.height = SPRITE;
  const g = c.getContext("2d")!;
  const mid = SPRITE / 2;
  g.lineCap = "round";
  g.strokeStyle = g.fillStyle = "#f4f7fb";
  const dab = (x: number, y: number, r: number, a: number) => {
    const soft = g.createRadialGradient(x, y, 0, x, y, r);
    soft.addColorStop(0, `rgba(244,247,251,${a})`);
    soft.addColorStop(1, "rgba(244,247,251,0)");
    g.fillStyle = soft;
    g.fillRect(x - r, y - r, r * 2, r * 2);
  };
  const stroke = (x0: number, y0: number, x1: number, y1: number, width: number) => {
    g.lineWidth = width;
    g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke();
  };
  const arms = 5 + Math.floor(rnd() * 3);
  const turn = rnd() * 6.28;
  for (let i = 0; i < arms; i++) {
    const a = turn + (i / arms) * 6.28 + (rnd() - 0.5) * 0.8;
    const len = 12 + rnd() * 17;
    const x = mid + Math.cos(a) * len, y = mid + Math.sin(a) * len;
    g.globalAlpha = 0.6 + rnd() * 0.4;
    stroke(mid, mid, x, y, 2.6 + rnd() * 2.2);
    for (let k = 0; k < 2; k++) {
      const at = 0.4 + rnd() * 0.45, side = a + (k ? 1 : -1) * (0.8 + rnd() * 0.4), twig = len * (0.2 + rnd() * 0.3);
      const bx = mid + (x - mid) * at, by = mid + (y - mid) * at;
      stroke(bx, by, bx + Math.cos(side) * twig, by + Math.sin(side) * twig, 1.8 + rnd() * 1.4);
    }
    g.globalAlpha = 1;
    dab(x, y, 3 + rnd() * 4, 0.55);
  }
  for (let i = 0; i < 5; i++) dab(mid + (rnd() - 0.5) * 16, mid + (rnd() - 0.5) * 16, 7 + rnd() * 8, 0.6);
  return c;
}

/** Snow falling past the wall, in three depths, drifting with the pointer or the phone's tilt. Decorative only. */
export function Snow({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, dpr = 1, raf = 0, visible = true, px = 0, tx = 0, last = 0;
    let seed = 11;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const shapes = Array.from({ length: 16 }, () => clump(rnd));
    const flakes = Array.from({ length: 150 }, (_, i) => ({ x: rnd(), y: rnd(), z: rnd(), s: rnd() * 6, k: i % shapes.length, a: rnd() * 6.28, spin: (rnd() - 0.5) * 1.4 }));
    const resize = () => {
      dpr = Math.min(devicePixelRatio || 1, 2);
      w = cv.clientWidth; h = cv.clientHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (still || !visible) draw(0, 0);
    };
    const draw = (time: number, dt: number) => {
      px += (tx - px) * 0.04;
      ctx.clearRect(0, 0, w, h);
      for (const f of flakes) {
        if (!still) {
          f.y += (0.025 + f.z * 0.09) * dt;
          f.x += (Math.sin(time * 0.8 + f.s) * 0.016 + Math.sin(time * 1.9 + f.s * 3) * 0.006) * (0.4 + f.z) * dt;
          f.a += f.spin * dt;
          if (f.y > 1.02) { f.y = -0.02; f.x = rnd(); }
        }
        // Most flakes are far off and small; a few pass close.
        const size = (2.8 + Math.pow(f.z, 3) * 13) * (w > 900 ? 1.3 : 1);
        ctx.globalAlpha = 0.3 + f.z * 0.55;
        const x = (((f.x * w - px * (0.3 + f.z) * 26) % w) + w) % w;
        // Turn in the plane, and narrow and widen as the flake tumbles edge-on.
        const tumble = 0.45 + 0.55 * Math.abs(Math.cos(time * (0.6 + f.z) + f.s));
        ctx.setTransform(dpr, 0, 0, dpr, x * dpr, f.y * h * dpr);
        ctx.rotate(f.a);
        ctx.scale(tumble, 1);
        ctx.drawImage(shapes[f.k]!, -size / 2, -size / 2, size, size);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.globalAlpha = 1;
    };
    const frame = (t: number) => {
      const dt = last ? Math.min(0.05, (t - last) / 1000) : 0;
      last = t;
      draw(t / 1000, dt);
      if (visible) raf = requestAnimationFrame(frame);
    };
    const onMove = (e: PointerEvent) => { tx = (e.clientX / innerWidth - 0.5) * 2; };
    const onTilt = (e: DeviceOrientationEvent) => { if (e.gamma != null) tx = Math.max(-1, Math.min(1, e.gamma / 30)); };
    const io = new IntersectionObserver(([en]) => {
      visible = !!en?.isIntersecting;
      cancelAnimationFrame(raf); last = 0;
      if (visible && !still) raf = requestAnimationFrame(frame);
    });
    const ro = new ResizeObserver(resize);
    ro.observe(cv); io.observe(cv);
    if (!still) { addEventListener("pointermove", onMove, { passive: true }); addEventListener("deviceorientation", onTilt, { passive: true }); }
    return () => { cancelAnimationFrame(raf); io.disconnect(); ro.disconnect(); removeEventListener("pointermove", onMove); removeEventListener("deviceorientation", onTilt); };
  }, []);
  return <canvas ref={ref} className={className} aria-hidden="true" />;
}
