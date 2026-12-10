import type { ReactNode } from "react";
import { STATE_TEXT, label, num, span } from "@/lib/format";
import { ROUTE } from "@/lib/outline";
import type { Interval, MalotiRecord, SkillRow } from "@/lib/types";

/** A titled block of content separated by a hairline, not a card. */
export function Block({ children, title, note }: { children?: ReactNode; title?: ReactNode; note?: ReactNode }) {
  return (
    <div className="block reveal">
      {(title || note) && (
        <div className="block-head">
          {title && <h3>{title}</h3>}
          {note && <p className="sub">{note}</p>}
        </div>
      )}
      {children && <div className="block-body">{children}</div>}
    </div>
  );
}

/** Split title: heading on the left, the short explanation on the right. */
export function Section({ title, intro, children, id }: { title: ReactNode; intro?: ReactNode; children?: ReactNode; id?: string }) {
  return (
    <section className="section" id={id}>
      <div className="split">
        <h2>{title}</h2>
        {intro && <p className="intro">{intro}</p>}
      </div>
      {children}
    </section>
  );
}

export function PageHead({ title, children }: { title: ReactNode; children?: ReactNode }) {
  return (
    <header className="pagehead">
      <h1>{title}</h1>
      {children && <p className="lede">{children}</p>}
    </header>
  );
}

export function Chip({ state, text }: { state: string; text?: string }) {
  return <span className={`chip s-${state}`}>{text ?? STATE_TEXT[state] ?? state}</span>;
}

type Camp = { t: string; d: string; s: string };

export function camps(record: MalotiRecord): Camp[] {
  const { lock, development: dev } = record;
  const attOk = Object.values(record.attestations).filter((v) => v?.value === "yes").length;
  const nAtt = record.required_attestations.length;
  const out: Camp[] = [
    { t: "Data", d: dev ? "Satellite and forecast data loaded" : "Not loaded yet", s: dev ? "pass" : "todo" },
    { t: "Practice run", d: dev ? `Practice year analysed, ${dev.power.events} snowy site-mornings` : "Not run yet", s: dev ? (dev.power.ok ? "pass" : "worse") : "todo" },
    { t: "Human checks", d: `${attOk} of ${nAtt} signed off`, s: attOk === nAtt && dev ? "pass" : "todo" },
    { t: "Lock", d: lock.state === "valid" ? "Study plan, code and data locked" : lock.state === "invalid" ? "Changed since locking" : "Not locked", s: lock.state === "valid" ? "pass" : lock.state === "invalid" ? "worse" : "todo" },
  ];
  for (const st of record.stages) {
    const base = `Learn ${st.train_years.join(" and ")}, graded on ${st.test_year}. `;
    let d = base + { sealed: "Sealed", opened: "Opened once", errored: "Failed, may retry" }[st.state];
    if (st.result?.holdout_status === "reopened_not_a_clean_holdout") d = base + "Reopened, no longer counts";
    out.push({ t: st.role === "primary" ? "Main test" : "Second test", d, s: st.state === "opened" ? "pass" : "todo" });
  }
  return out;
}

const TOPY = Math.min(...ROUTE.map((p) => p[1]));
const PTS: [number, number][] = ROUTE.map(([x, y]) => [x, (y - TOPY) * 1.25]);
const PH = Math.max(...PTS.map((p) => p[1]));
const yAt = (x: number) => {
  for (let i = 1; i < PTS.length; i++) {
    const [x0, y0] = PTS[i - 1]!, [x1, y1] = PTS[i]!;
    if (x <= x1) return y0 + ((x - x0) / (x1 - x0 || 1)) * (y1 - y0);
  }
  return PTS[PTS.length - 1]![1];
};

/** Progress drawn along the Amphitheatre skyline: each stage is a camp on the way to the Sentinel. */
export function Ascent({ record }: { record: MalotiRecord }) {
  const cs = camps(record);
  const n = cs.length;
  const summit = PTS.filter((p) => p[1] <= 0.6);
  const peakX = summit.reduce((a, p) => a + p[0], 0) / summit.length;
  const xs = cs.map((_, i) => 4 + (i / Math.max(1, n - 1)) * (peakX - 4));
  const done = cs.reduce((k, c, i) => (c.s === "pass" ? i : k), -1);
  const cut = done >= 0 ? xs[done]! : 0;
  const walked = [...PTS.filter(([x]) => x <= cut), [cut, yAt(cut)] as [number, number]];
  const TOP = 1.5, VH = PH + TOP + 9;
  const Y = (y: number) => y + TOP;
  const body = `M0 ${VH} L` + PTS.map(([x, y]) => `${x} ${Y(y)}`).join(" L") + ` L100 ${VH} Z`;
  const layers = Array.from({ length: 12 }, (_, k) => {
    const s = 1 - (k + 1) * 0.065, dy = (k + 1) * 0.95;
    return "M" + PTS.map(([x, y]) => `${x} ${(Y(PH) - (PH - y) * s + dy).toFixed(2)}`).join(" L");
  });
  const passed = cs.filter((c) => c.s === "pass").length;
  return (
    <div className="ascent" style={{ ["--vh" as string]: VH }}>
      <div className="ascent-stage">
        <svg viewBox={`0 0 100 ${VH}`} preserveAspectRatio="none" role="img" aria-label={`${passed} of ${n} stages complete`}>
          <defs>
            <linearGradient id="asc-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#0e2742" />
              <stop offset=".75" stopColor="#030b17" />
            </linearGradient>
            <clipPath id="asc-clip"><path d={body} /></clipPath>
          </defs>
          <path d={body} fill="url(#asc-fill)" />
          <g clipPath="url(#asc-clip)">
            {layers.map((d, k) => <path key={k} d={d} className="layer" style={{ opacity: 0.5 - k * 0.036 }} />)}
          </g>
          <path d={"M" + PTS.map(([x, y]) => `${x} ${Y(y)}`).join(" L")} className="ridge" />
          {walked.length > 1 && <path d={"M" + walked.map(([x, y]) => `${x} ${Y(y)}`).join(" L")} className="walked" pathLength={1} />}
        </svg>
        {xs.map((x, i) => {
          const c = cs[i]!, f = Y(yAt(x)) / VH, row = i % 2;
          return (
            <div key={c.t} className={`camp s-${c.s} row${row}${x > 72 ? " end" : ""}`} style={{ left: `${x}%`, ["--f" as string]: f }}>
              <div className="camp-label">
                <span className="n">{String(i + 1).padStart(2, "0")}</span>
                <strong>{c.t}</strong>
                <span className="d">{c.d}</span>
              </div>
              <span className="leader" />
              <span className="pin" />
            </div>
          );
        })}
      </div>
      <ol className="camps">
        {cs.map((c, i) => (
          <li key={c.t} className={`s-${c.s}`}>
            <span className="n">{String(i + 1).padStart(2, "0")}</span>
            <div><strong>{c.t}</strong><span className="sub">{c.d}</span></div>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function SkillTable({ models }: { models: Record<string, SkillRow> }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>Model</th><th className="num">Skill</th><th className="num">Likely range (95%)</th></tr>
        </thead>
        <tbody>
          {Object.entries(models).filter(([, m]) => m.skill_vs_reference !== undefined).map(([n, m]) => (
            <tr key={n}>
              <td>{label(n)}</td>
              <td className="num">{num(m.skill_vs_reference)}</td>
              <td className="num">{span(m.skill_95pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export const intervalText = (iv: Interval | null, nd: number) => (iv ? span(iv, nd) : "Not computed");
