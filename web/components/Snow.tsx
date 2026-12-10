"use client";

import { useEffect, useRef } from "react";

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
    const flakes = Array.from({ length: 170 }, () => ({ x: rnd(), y: rnd(), z: rnd(), s: rnd() * 6 }));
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
      ctx.fillStyle = "#f4f7fb";
      for (const f of flakes) {
        if (!still) {
          f.y += (0.025 + f.z * 0.09) * dt;
          f.x += Math.sin(time * 0.8 + f.s) * 0.012 * (0.4 + f.z) * dt;
          if (f.y > 1.02) { f.y = -0.02; f.x = rnd(); }
        }
        const r = 0.5 + f.z * f.z * 2.4;
        ctx.globalAlpha = 0.18 + f.z * 0.62;
        const x = (((f.x * w - px * (0.3 + f.z) * 26) % w) + w) % w;
        ctx.beginPath(); ctx.arc(x, f.y * h, r, 0, 7); ctx.fill();
      }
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
