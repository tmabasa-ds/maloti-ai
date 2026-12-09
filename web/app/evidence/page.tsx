import type { Metadata } from "next";
import { ForestChart, ReliabilityChart } from "@/components/Charts";
import { Block, Row, SkillTable, intervalText } from "@/components/Ui";
import { label, num, span } from "@/lib/format";
import { primary, record, robustness } from "@/lib/record";

export const metadata: Metadata = { title: "Evidence" };

export default function Evidence() {
  const pr = primary?.result;
  const mu = robustness?.result;
  const cv = record.development?.blocked_cv;
  const blocks = [];

  if (pr) {
    const v = pr.verdict;
    if (v.checks.length) {
      blocks.push(
        <Block key="checks">
          <h2>Three checks on the terrain model</h2>
          <p className="sub">All three must pass for the evidence to count as supportive. A pass means the 95% interval is entirely above zero.</p>
          <ul className="rows">
            {v.checks.map((c) => (
              <Row key={c.id} title={c.label} state={c.state} detail={c.interval ? `${c.unit}: ${intervalText(c.interval, c.unit.includes("difference") ? 4 : 3)}` : "Not computed"} />
            ))}
          </ul>
          <p className="sub">
            Context, not a pass mark: against weather plus a free intercept per site, the Brier difference is {span(v.context.terrain_vs_site_effects, 4)}. Free site intercepts are more
            flexible than four terrain columns, so they can win without terrain physics being wrong.
          </p>
        </Block>,
      );
    }
    blocks.push(
      <Block key="forest">
        <h2>How the models compare</h2>
        <p className="sub">Brier skill against the raw forecast, test season {pr.test_year}. Higher is better and zero means no gain.</p>
        <ForestChart result={pr} />
        <details>
          <summary>Numbers</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Model</th><th className="num">Brier</th><th className="num">Skill</th><th className="num">AUC</th></tr>
              </thead>
              <tbody>
                {Object.entries(pr.metrics).map(([n, m]) => (
                  <tr key={n}>
                    <td>{label(n)}</td>
                    <td className="num">{m.brier.toFixed(4)}</td>
                    <td className="num">{num(m.skill_vs_reference)}</td>
                    <td className="num">{m.roc_auc.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </Block>,
    );
    const u = pr.unseen_site;
    if (u.status === "ok" && u.models) {
      blocks.push(
        <Block key="unseen">
          <h2>Sites the model never saw</h2>
          <p className="sub">
            Each site and its neighbours within {u.buffer_km} km are held out of training, then scored in the test season. {u.held_out_sites} sites.
          </p>
          <SkillTable models={u.models} />
        </Block>,
      );
    }
    blocks.push(
      <Block key="cal">
        <h2>Calibration</h2>
        <p className="sub">Do stated probabilities match how often snow was seen? Test season {pr.test_year}.</p>
        <ReliabilityChart result={pr} />
      </Block>,
    );
  }

  if (mu) {
    const m = mu.metrics[mu.candidate]!;
    blocks.push(
      <Block key="upgrade">
        <h2>Model upgrade check</h2>
        <p className="sub">
          Train {mu.train_years.join(", ")}, test {mu.test_year}. {label(mu.candidate)}: skill {num(m.skill_vs_reference)} (95% {span(m.skill_95pct)}). Verdict: {mu.verdict.status.replace("_", " ")}.
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Forecast model version (assumed)</th><th className="num">Rows</th><th className="num">Events</th><th className="num">Skill</th></tr>
            </thead>
            <tbody>
              {Object.entries(mu.ifs_cycle_split).map(([k, v]) => (
                <tr key={k}>
                  <td>{k}</td>
                  <td className="num">{v.n}</td>
                  <td className="num">{v.events}</td>
                  <td className="num">{num(v.skill)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>,
    );
  }

  if (cv?.status === "ok" && cv.models) {
    blocks.push(
      <Block key="dev">
        <h2>Development check</h2>
        <p className="sub">
          Development years only. One site and its neighbours held out per month block, with a {cv.gap_days} day gap. Deliberately pessimistic. {cv.held_out_sites} sites.
        </p>
        <SkillTable models={cv.models} />
      </Block>,
    );
  }

  if (blocks.length === 0) {
    blocks.push(
      <Block key="none">
        <h2>No evidence yet</h2>
        <p className="sub">Test seasons are sealed. Nothing has been scored on them, so there are no comparisons to show.</p>
      </Block>,
    );
  }
  return <section>{blocks}</section>;
}
