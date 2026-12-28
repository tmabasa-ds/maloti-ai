import type { ReactNode } from "react";
import { STATE_TEXT, label, num, span } from "@/lib/format";
import { ROUTE } from "@/lib/outline";
import { FIRST, LAST, SNOWY } from "@/lib/practice";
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

type Camp = { k: string; t: string; d: string; s: string; icon: "peak" | "locked" | "open" };

/** The study's timeline: the winters it learns from, the lock, then the winters it is tested on. */
export function camps(record: MalotiRecord): Camp[] {
  const { lock } = record;
  const locked = lock.state === "valid";
  return [
    { k: `${FIRST}\u2013${String(LAST).slice(2)}`, t: "Development winters", d: `Used to build and compare the models, on ${SNOWY.toLocaleString("en-GB")} snowy site-mornings.`, s: "pass", icon: "peak" },
    { k: "Lock", t: "Rules fixed", d: locked ? "The plan, code and data can no longer change." : lock.state === "invalid" ? "Something changed since locking." : "Next. The plan is still a draft.", s: locked ? "pass" : lock.state === "invalid" ? "worse" : "todo", icon: locked ? "locked" : "open" },
    ...record.stages.map((st): Camp => {
      const reopened = st.result?.holdout_status === "reopened_not_a_clean_holdout";
      const d = reopened ? "Reopened, so it no longer counts." : { sealed: "Held back. We have not looked at its snow.", opened: "Opened once and graded.", errored: "Failed, may retry." }[st.state];
      return { k: String(st.test_year), t: "Test winter", d, s: reopened ? "worse" : st.state === "opened" ? "pass" : "todo", icon: st.state === "opened" ? "open" : "locked" };
    }),
  ];
}

const SEAL = { peak: "M12 24 L17 17 L21 21 L24 16 L29 24", locked: "M14 19h12v10H14zM16.5 19v-3a3.5 3.5 0 0 1 7 0v3", open: "M14 19h12v10H14zM16.5 19v-3a3.5 3.5 0 0 1 7 0" };
function Seal({ icon }: { icon: Camp["icon"] }) {
  return <svg className="seal" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="18" /><path d={SEAL[icon]} /></svg>;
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

/** The timeline drawn along the Amphitheatre skyline: each stop is a camp on the way to the Sentinel. */
export function Ascent({ record }: { record: MalotiRecord }) {
  const cs = camps(record);
  const n = cs.length;
  const summit = PTS.filter((p) => p[1] <= 0.6);
  const peakX = summit.reduce((a, p) => a + p[0], 0) / summit.length;
  const START = 13; // leaves room for a walked stretch before the first camp
  const xs = cs.map((_, i) => START + (i / Math.max(1, n - 1)) * (peakX - START));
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
              <stop offset="1" stopColor="#0e2742" stopOpacity="0" />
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
            <div key={c.k} className={`camp s-${c.s} row${row}${x > 72 ? " end" : ""}`} style={{ left: `${x}%`, ["--f" as string]: f }}>
              <div className="camp-label">
                <Seal icon={c.icon} />
                <span className="yr">{c.k}</span>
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
        {cs.map((c) => (
          <li key={c.k} className={`s-${c.s}`}>
            <Seal icon={c.icon} />
            <div><span className="yr">{c.k}</span><strong>{c.t}</strong><span className="sub">{c.d}</span></div>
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
