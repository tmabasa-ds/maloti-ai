import { HILLS, SKYLINE, VIEW } from "@/lib/outline";

const line = (p: [number, number][]) => "M" + p.map(([x, y]) => `${x.toFixed(2)} ${y.toFixed(2)}`).join(" L");
const yAt = (x: number) => {
  for (let i = 1; i < SKYLINE.length; i++) {
    const [x0, y0] = SKYLINE[i - 1]!, [x1, y1] = SKYLINE[i]!;
    if (x <= x1) return y0 + ((x - x0) / (x1 - x0 || 1)) * (y1 - y0);
  }
  return SKYLINE[SKYLINE.length - 1]![1];
};

/** Deterministic jitter so the server and the browser draw the same cliff. */
const rnd = (i: number) => {
  const s = Math.sin(i * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};

const { w: W, h: H } = VIEW;
const WALL = `${line(SKYLINE)} L${W} ${H} L0 ${H} Z`;

/** Basalt bands: near-horizontal lines broken into ledges, drawn inside the wall. */
const STRATA = Array.from({ length: 34 }, (_, k) => {
  const y = 4.6 + k * 0.5 + rnd(k) * 0.18;
  const segs: string[] = [];
  let x = rnd(k + 50) * 3;
  let j = 0;
  while (x < W) {
    const len = 2.5 + rnd(k * 31 + j) * 9;
    const tilt = (rnd(k * 7 + j) - 0.5) * 0.25;
    segs.push(`M${x.toFixed(2)} ${y.toFixed(2)} L${Math.min(W, x + len).toFixed(2)} ${(y + tilt).toFixed(2)}`);
    x += len + 0.4 + rnd(k * 13 + j) * 2.2;
    j++;
  }
  return { d: segs.join(" "), o: 0.05 + rnd(k + 9) * 0.1 + (k < 10 ? 0.06 : 0) };
});

/** Gullies: short vertical cuts falling from the rim. */
const GULLIES = Array.from({ length: 46 }, (_, i) => {
  const x = 20 + rnd(i + 200) * 78;
  const top = yAt(x) + 0.2;
  const len = 0.8 + rnd(i + 400) * 3.2;
  return `M${x.toFixed(2)} ${top.toFixed(2)} L${(x + (rnd(i) - 0.5) * 0.4).toFixed(2)} ${(top + len).toFixed(2)}`;
}).join(" ");

/**
 * Phones only. The wide foothills stretch into flat blue polygons on a tall screen, so phones get
 * their own: three craggy ridges, each with shaded spurs and gullies, fading out above the text.
 * Phones show x from about 47 to 99 of the drawing.
 */
type Pt = [number, number];

/** Break each straight run into crags (midpoint displacement, deterministic). */
const crag = (pts: Pt[], seed: number): Pt[] => {
  let p = pts;
  for (let pass = 0; pass < 4; pass++) {
    const amp = 0.55 / Math.pow(1.85, pass);
    p = p.flatMap((a, i): Pt[] => {
      const b = p[i + 1];
      return b ? [a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + (rnd(seed + pass * 101 + i * 7) - 0.5) * 2 * amp]] : [a];
    });
  }
  return p;
};

const RIDGES = ([
  { pts: [[30, 23], [42, 21], [47, 19.6], [52, 17.8], [56, 19.4], [61, 17.9], [67, 19.3], [73, 16.2], [77, 17.1], [83, 15], [87, 14.6], [91, 16.3], [95, 15.4], [101, 17]], top: "#34456a", low: "#13233f", rim: "#cfe0f2", ro: 0.6, depth: 6 },
  { pts: [[30, 22], [43, 20.8], [50, 23.3], [57, 21.3], [63, 23], [70, 21.4], [77, 23.4], [85, 20.3], [90, 19.9], [95, 22], [101, 20.6]], top: "#1f3153", low: "#0a172c", rim: "#a9c4e2", ro: 0.45, depth: 5.5 },
  { pts: [[30, 26], [42, 27], [48, 24.8], [54, 26.4], [60, 27.6], [67, 25.2], [74, 27.2], [82, 25], [88, 26.4], [94, 24.2], [101, 25.2]], top: "#122240", low: "#030b17", rim: "#8fadd0", ro: 0.32, depth: 4.5 },
] as const).map((r, k) => {
  const top = crag(r.pts.map(([x, y]) => [x, y + 0.9] as Pt), 5000 + k * 977);
  // Summits: the highest point within a short reach on either side.
  const peaks = top.filter(([x, y], i) => x > 40 && top.slice(Math.max(0, i - 9), i + 10).every(([, v]) => y <= v));
  const spurs = peaks.map(([x, y], i) => {
    const d = r.depth * (0.75 + rnd(k * 50 + i) * 0.5);
    const lean = (i % 3 === 2 ? -1 : 1) * (0.9 + rnd(k * 90 + i) * 2.2);
    const ridge = crag([[x, y], [x + lean * 0.2, y + d * 0.28], [x + lean * 0.65, y + d * 0.5], [x + lean * 0.7, y + d * 0.74], [x + lean, y + d]], 7000 + k * 31 + i).map(([a, b], j): Pt => (j % 16 ? [a + (rnd(k * 70 + i * 17 + j) - 0.5) * 0.22, b] : [a, b]));
    const at = top.findIndex(([px]) => px === x);
    const flank = top.slice(at, at + 9);
    const end = flank[flank.length - 1]!;
    const foot = `${((end[0] + x + lean) / 2).toFixed(2)} ${(y + d * 0.72).toFixed(2)}`;
    return { shade: `${line(flank)} L${foot} L${[...ridge].reverse().map(([a, b]) => `${a.toFixed(2)} ${b.toFixed(2)}`).join(" L")} Z`, crest: line(ridge) };
  });
  const gullies = Array.from({ length: 46 }, (_, i) => {
    const [x, y] = top[Math.floor(rnd(k * 300 + i) * (top.length - 1))]!;
    const near = peaks.reduce((n, [px]) => (Math.abs(px - x) < Math.abs(n - x) ? px : n), 1e3);
    const len = 0.5 + rnd(k * 400 + i) ** 2 * r.depth * 0.5;
    const dx = (x < near ? -1 : 1) * (0.25 + rnd(k * 500 + i) * 0.6) * len * 0.8;
    return `M${x.toFixed(2)} ${(y + 0.2).toFixed(2)} q${(dx * 0.25).toFixed(2)} ${(len * 0.6).toFixed(2)} ${dx.toFixed(2)} ${len.toFixed(2)}`;
  }).join(" ");
  return { ...r, line: line(top), fill: `${line(top)} L101 ${H + 6} L30 ${H + 6} Z`, peak: Math.min(...top.map(([, y]) => y)), spurs, gullies };
});

/** A night sky with the brightest stars kept clear of the wall. */
const STARS = Array.from({ length: 90 }, (_, i) => ({ x: rnd(i + 900) * 100, y: rnd(i + 1300) * 60, r: 0.04 + Math.pow(rnd(i + 1700), 3) * 0.13, o: 0.25 + rnd(i + 2100) * 0.6 }));

/** A survey-style mark on the block people know by name. dir: which way the label hangs. */
const PINS = [{ x: 90.6, name: "The Sentinel", h: "3,165 m", dir: "up" }] as const;

/**
 * The Amphitheatre, Drakensberg, at last light: the Eastern Buttress on the left, the flat
 * basalt wall, the Sentinel on the right, foothills rolling up from the Free State side.
 * A stylised drawing, traced from a photograph. Decorative only.
 */
export function Amphitheatre({ className, pins = false }: { className?: string; pins?: boolean }) {
  return (
    <div className={`amph ${className ?? ""}`} aria-hidden="true">
      <svg className="amph-stars" viewBox="0 0 100 60" preserveAspectRatio="xMidYMid slice">
        {STARS.map((s, i) => <circle key={i} cx={s.x} cy={s.y} r={s.r} fill="#eef2f6" opacity={s.o} />)}
      </svg>
      <svg className="amph-land" viewBox={`10 0 ${W - 10} ${H}`} preserveAspectRatio="none">
        <defs>
          <linearGradient id="am-wall" x1="0" y1="0" x2="0" y2="1">
            <stop offset=".1" stopColor="#3a3f5e" />
            <stop offset=".38" stopColor="#1c2a46" />
            <stop offset=".7" stopColor="#0c1a2f" />
          </linearGradient>
          <linearGradient id="am-glow" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0" stopColor="#f2b8a0" stopOpacity="0" />
            <stop offset=".55" stopColor="#f2b8a0" stopOpacity=".1" />
            <stop offset=".95" stopColor="#f2b8a0" stopOpacity=".32" />
          </linearGradient>
          <linearGradient id="am-mist" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#0b1f38" stopOpacity="0" />
            <stop offset="1" stopColor="#0b1f38" stopOpacity=".85" />
          </linearGradient>
          <linearGradient id="am-h0" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2a3b5c" /><stop offset=".45" stopColor="#101f38" /></linearGradient>
          <linearGradient id="am-h1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1f3152" /><stop offset=".55" stopColor="#0a172b" /></linearGradient>
          <linearGradient id="am-h2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0a1830" /><stop offset=".6" stopColor="#030b17" /></linearGradient>
          {RIDGES.map((r, k) => (
            <linearGradient key={k} id={`am-r${k}`} gradientUnits="userSpaceOnUse" x1="0" y1={r.peak} x2="0" y2={r.peak + 13}>
              <stop offset="0" stopColor={r.top} />
              <stop offset="1" stopColor={r.low} />
            </linearGradient>
          ))}
          <linearGradient id="am-shade" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#030b17" stopOpacity=".55" />
            <stop offset="1" stopColor="#030b17" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="am-foot" gradientUnits="userSpaceOnUse" x1="0" y1="24" x2="0" y2="30.5">
            <stop offset="0" stopColor="#030b17" stopOpacity="0" />
            <stop offset="1" stopColor="#030b17" />
          </linearGradient>
          <clipPath id="am-clip"><path d={WALL} /></clipPath>
          <filter id="am-blur" x="-5%" y="-50%" width="110%" height="200%"><feGaussianBlur stdDeviation=".35" /></filter>
        </defs>
        <g className="amph-wall">
          <path d={WALL} fill="url(#am-wall)" />
          <path d={WALL} fill="url(#am-glow)" />
          <g clipPath="url(#am-clip)" fill="none" strokeLinecap="round">
            {STRATA.map((s, k) => <path key={k} d={s.d} stroke="#c9d6e6" strokeWidth=".8" vectorEffect="non-scaling-stroke" opacity={s.o} />)}
            <path d={GULLIES} stroke="#030b17" strokeWidth=".7" opacity=".35" vectorEffect="non-scaling-stroke" />
          </g>
          <path d={line(SKYLINE)} fill="none" stroke="#f2b8a0" strokeWidth="2.4" opacity=".35" filter="url(#am-blur)" vectorEffect="non-scaling-stroke" />
          <path d={line(SKYLINE)} fill="none" stroke="#f6d3c4" strokeWidth="1.1" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
        </g>
        <rect x="0" y="12" width={W} height={H - 12} fill="url(#am-mist)" className="amph-mist" />
        {HILLS.map((p, i) => (
          <g key={i} className={`amph-hill h${i}`}>
            <path d={`${line(p)} L${p[p.length - 1]![0]} ${H} L${p[0]![0]} ${H} Z`} fill={`url(#am-h${i})`} />
            <path d={line(p)} fill="none" stroke="#bcd6ee" strokeOpacity={0.45 - i * 0.1} strokeWidth="1" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
          </g>
        ))}
        <g className="amph-phone">
          {RIDGES.map((r, k) => (
            <g key={k} className="amph-ridge">
              <path d={r.fill} fill={`url(#am-r${k})`} />
              {r.spurs.map((p, i) => (
                <g key={i}>
                  <path d={p.shade} fill="url(#am-shade)" />
                  <path d={p.crest} fill="none" stroke={r.rim} strokeOpacity={r.ro * 0.4} strokeWidth=".8" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
                </g>
              ))}
              <path d={r.gullies} fill="none" stroke={r.rim} strokeOpacity={r.ro * 0.3} strokeWidth=".7" vectorEffect="non-scaling-stroke" />
              <path d={r.line} fill="none" stroke={r.rim} strokeOpacity={r.ro} strokeWidth="1" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
            </g>
          ))}
          <rect x="0" y="24" width={W} height={H - 4} fill="url(#am-foot)" />
        </g>
      </svg>
      {pins && (
        <div className="amph-pins">
          {PINS.map((p) => (
            <span key={p.name} className={`pin pin-${p.dir}`} style={{ left: `${((p.x - 10) / (W - 10)) * 100}%`, top: `${(yAt(p.x) / H) * 100}%` }}>
              <span className="pin-label"><b>{p.name}</b>{p.h}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
