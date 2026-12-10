import { num } from "@/lib/format";
import type { Check, StageResult } from "@/lib/types";

/** Standard normal CDF (Abramowitz and Stegun 7.1.26). */
function phi(z: number) {
  const t = 1 / (1 + 0.3275911 * Math.abs(z) / Math.SQRT2);
  const y = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-(z * z) / 2);
  return z >= 0 ? (1 + y) / 2 : (1 - y) / 2;
}

const STATUS: Record<string, string> = {
  supported: "Supported.",
  not_supported: "Not supported.",
  inconclusive: "Inconclusive.",
  underpowered: "Too few snow days.",
};

const PLAIN: Record<string, string> = {
  supported: "The terrain model beat all three rivals on a season it had never seen.",
  not_supported: "The terrain model did worse than a simpler rival. On this evidence, the terrain does not help.",
  inconclusive: "So far the terrain model cannot be told apart from simpler forecasts. It needs more seasons or more sites before it can claim a win.",
  underpowered: "Too few snowy mornings were seen to judge either way.",
};

/** Plain questions for each test, keyed by the engine's check id. */
const ASK: Record<string, [string, string]> = {
  vs_reference: ["Does it beat the weather forecast alone?", "How much forecast error it removes"],
  vs_weather_only: ["Does the terrain add anything to the weather?", "The same model, with and without the terrain"],
  unseen_vs_weather_only: ["Does it still work at sites it never trained on?", "Sites left out of training, then graded"],
};

const W = 1000, H = 150, BASE = 128, PEAK = 22;

/** One test as a ridge: the approximate sampling distribution, split at zero. */
function Ridge({ c, i }: { c: Check; i: number }) {
  const iv = c.interval!;
  const mean = (iv[0] + iv[1]) / 2, sd = (iv[1] - iv[0]) / 3.92 || 1e-9;
  const M = Math.max(Math.abs(mean) + 3.4 * sd, 1e-9);
  const X = (v: number) => W / 2 + (v / M) * (W / 2);
  const pts: string[] = [];
  for (let k = 0; k <= 160; k++) {
    const v = -M + (2 * M * k) / 160;
    const d = Math.exp(-0.5 * ((v - mean) / sd) ** 2);
    pts.push(`${X(v).toFixed(1)} ${(BASE - d * (BASE - PEAK)).toFixed(1)}`);
  }
  const line = "M" + pts.join(" L");
  const area = `${line} L${W} ${BASE} L0 ${BASE} Z`;
  const nd = c.unit.includes("difference") ? 4 : 3;
  const id = `r${i}`;
  return (
    <div className="ridge-plot" aria-hidden="true">
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="ridge-svg">
      <defs>
        <linearGradient id={`${id}g`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#f2b8a0" stopOpacity=".95" />
          <stop offset="1" stopColor="#f2b8a0" stopOpacity=".12" />
        </linearGradient>
        <clipPath id={`${id}l`}><rect x="0" y="0" width={W / 2} height={H} /></clipPath>
        <clipPath id={`${id}r`}><rect x={W / 2} y="0" width={W / 2} height={H} /></clipPath>
      </defs>
      <g className="grow">
        <path d={area} clipPath={`url(#${id}l)`} className="below" />
        <path d={area} clipPath={`url(#${id}r)`} fill={`url(#${id}g)`} />
        <path d={line} className="crest" />
      </g>
      <line x1={0} x2={W} y1={BASE} y2={BASE} className="base" />
      {[iv[0], iv[1]].map((v, k) => (
        <line key={k} x1={X(v)} x2={X(v)} y1={BASE} y2={BASE + 7} className="tick" />
      ))}
      <line x1={W / 2} x2={W / 2} y1={0} y2={H} className="zero" />
    </svg>
    {[iv[0], iv[1]].map((v, k) => (
      <span key={k} className={`tv ${k ? "hi" : "lo"}`} style={{ left: `${(X(v) / W) * 100}%` }}>{num(v, nd)}</span>
    ))}
    </div>
  );
}

/** The three tests as ridges on one zero line. */
export function Ridges({ checks: all }: { checks: Check[] }) {
  const checks = all.filter((c) => c.interval);
  return (
    <div className="ridges" role="img" aria-label={checks.map((c) => `${c.label}: ${c.state}`).join(". ")}>
      <div className="ridges-axis" aria-hidden="true">
        <span>Simpler model better</span>
        <span className="z">No difference</span>
        <span>Terrain model better</span>
      </div>
      {checks.map((c, i) => {
        const iv = c.interval!;
        const mean = (iv[0] + iv[1]) / 2, sd = (iv[1] - iv[0]) / 3.92;
        const share = Math.round(phi(mean / sd) * 100);
        return (
          <div key={c.id} className={`ridge-row s-${c.state}`} >
            <div className="ridge-label">
              <span className="n">{String(i + 1).padStart(2, "0")}</span>
              <h3>{ASK[c.id]?.[0] ?? c.label}</h3>
              <p>{ASK[c.id]?.[1] ?? c.unit}</p>
            </div>
            <Ridge c={c} i={i} />
            <div className="ridge-score">
              <strong>{share}%</strong>
              <span>leans better, needs 97.5%</span>
              <span className="meter" aria-hidden="true">
                <span className="fill" style={{ width: `${share}%` }} />
                <span className="mark" style={{ left: "97.5%" }} />
              </span>
            </div>
          </div>
        );
      })}
      <p className="ridges-note">
        Each curve shows the range of results a test could plausibly give, rebuilt from its 95% interval, whose ends are printed underneath. Right of the line means the terrain model did better. A test passes only when 97.5% of its curve sits to the right, the tick on each bar.
      </p>
    </div>
  );
}

/** The verdict as three ridges on one zero line. A pass needs 97.5% of a ridge right of zero. */
export function Verdict({ r }: { r: StageResult }) {
  return (
    <section className="verdict">
      <div className="wrap">
        <div className="verdict-head">
          <h2 className={`verdict-word s-${r.verdict.status}`}>{STATUS[r.verdict.status] ?? r.verdict.status}</h2>
          <div className="verdict-say">
            <p>{PLAIN[r.verdict.status] ?? r.verdict.plain}</p>
            <p className="mute">
              To count as a win, the terrain model must pass three tests on a season it has never seen, here {r.test_year}, with {r.events_test} snowy site-mornings.
            </p>
          </div>
        </div>
        <Ridges checks={r.verdict.checks} />
      </div>
    </section>
  );
}
