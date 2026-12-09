import type { ReactNode } from "react";
import { STATE_TEXT, label, num, span } from "@/lib/format";
import type { Interval, MalotiRecord, SkillRow, StageResult } from "@/lib/types";

export function Block({ children }: { children: ReactNode }) {
  return <div className="block">{children}</div>;
}

export function Chip({ state, text }: { state: string; text?: string }) {
  return <span className={`chip s-${state}`}>{text ?? STATE_TEXT[state] ?? state}</span>;
}

export function Row({ title, detail, state }: { title: string; detail: ReactNode; state: string }) {
  return (
    <li className="row">
      <div>
        <strong>{title}</strong>
        <span className="sub">{detail}</span>
      </div>
      <Chip state={state} />
    </li>
  );
}

export function Lights({ result }: { result: StageResult | null | undefined }) {
  const names = { vs_reference: "Raw forecast", vs_weather_only: "Weather only", unseen_vs_weather_only: "Unseen sites" } as const;
  if (!result || result.verdict.checks.length === 0) return null;
  return (
    <ul className="lights" aria-label="Three checks on the terrain model">
      {result.verdict.checks.map((c) => (
        <li key={c.id} className={`light s-${c.state}`}>
          <span className="lamp" />
          <strong>{names[c.id]}</strong>
          <span className="sub">{STATE_TEXT[c.state] ?? c.state}</span>
        </li>
      ))}
    </ul>
  );
}

export function Ladder({ record }: { record: MalotiRecord }) {
  const { lock, development: dev } = record;
  const attOk = Object.values(record.attestations).filter((v) => v?.value === "yes").length;
  const nAtt = record.required_attestations.length;
  type Step = [string, string, string];
  const steps: Step[] = [
    ["Data", dev ? "Observations and forecasts loaded" : "Not loaded yet", dev ? "pass" : "todo"],
    ["Development", dev ? `${dev.power.events} snow site-days in the development year` : "Audit not run", dev ? (dev.power.ok ? "pass" : "worse") : "todo"],
    ["Gates", `${attOk} of ${nAtt} verified by a person${record.synthetic ? ", waived for synthetic data" : ""}`, (attOk === nAtt || record.synthetic) && dev ? "pass" : "todo"],
    ["Freeze", lock.state === "valid" ? "Protocol, code and inputs fixed" : lock.state === "invalid" ? "Changed since freezing" : "Not frozen", lock.state === "valid" ? "pass" : lock.state === "invalid" ? "worse" : "todo"],
  ];
  for (const st of record.stages) {
    const base = `Train ${st.train_years.join(", ")}, test ${st.test_year}. `;
    let sub = base + { sealed: "Sealed", opened: "Opened once", errored: "Retry allowed" }[st.state];
    if (st.result?.holdout_status === "reopened_not_a_clean_holdout") sub = base + "Reopened, no longer a clean holdout";
    steps.push([st.role === "primary" ? "Primary test" : "Model upgrade check", sub, st.state === "opened" ? "pass" : "todo"]);
  }
  return (
    <ol className="ladder">
      {steps.map(([t, d, s]) => (
        <li key={t} className={`step s-${s}`}>
          <span className="node" />
          <div>
            <strong>{t}</strong>
            <span className="sub">{d}</span>
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Model / skill / 95% interval table used for unseen-site and development checks. */
export function SkillTable({ models }: { models: Record<string, SkillRow> }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr><th>Model</th><th className="num">Skill</th><th className="num">95% interval</th></tr>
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
