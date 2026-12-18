import type { Metadata } from "next";
import { ForestChart, ReliabilityChart } from "@/components/Charts";
import { Block, PageHead, SkillTable } from "@/components/Ui";
import { Ridges } from "@/components/Verdict";
import { Winters } from "@/components/Winters";
import { label, num, span } from "@/lib/format";
import { primary, record, robustness } from "@/lib/record";

export const metadata: Metadata = { title: "Results" };

export default function Evidence() {
  const pr = primary?.result;
  const mu = robustness?.result;
  const cv = record.development?.blocked_cv;
  const blocks = [];

  if (pr) {
    const v = pr.verdict;
    if (v.checks.length) {
      blocks.push(
        <Block key="checks" title="The three tests" note={<>The terrain model needs to pass all three.</>}>
          <Ridges checks={v.checks} />
          <p className="sub">
            For context, not a pass mark: a model that simply learns each site&apos;s habit (how often it tends to hold snow) differs from the terrain model by {span(v.context.terrain_vs_site_effects, 4)} in forecast error.
            Learning each site&apos;s habit is more flexible than four terrain measures, so it can win without the terrain idea being wrong.
          </p>
        </Block>,
      );
    }
    blocks.push(
      <Block key="forest" title="How the models compare" note={<>How much each model cuts forecast error (Brier score) compared with the weather forecast alone, in the {pr.test_year} test season. Zero means no gain; right is better.</>}>
        <ForestChart result={pr} />
        <details>
          <summary>Numbers</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr><th>Model</th><th className="num">Error (Brier)</th><th className="num">Skill</th><th className="num">Ranking (AUC)</th></tr>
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
        <Block key="unseen" title="Sites the model never saw" note={<>
            Can it forecast a place it has never learned from? Each site, and every neighbour within {u.buffer_km} km, is left out of training and then graded. {u.held_out_sites} sites.
          </>}>
          <SkillTable models={u.models} />
        </Block>,
      );
    }
    blocks.push(
      <Block key="cal" title="Does 30% mean 30%?" note={<>When a model says 30%, does snow show up about 30% of the time? Points on the diagonal mean yes. Test season {pr.test_year}.</>}>
        <ReliabilityChart result={pr} />
      </Block>,
    );
  }

  if (mu) {
    const m = mu.metrics[mu.candidate]!;
    blocks.push(
      <Block key="upgrade" title="After the forecast upgrade" note={<>
          The weather model behind the forecast changed, so the study runs a second test. Learned from {mu.train_years.join(", ")}, graded on {mu.test_year}. {label(mu.candidate)}: skill {num(m.skill_vs_reference)}, likely range {span(m.skill_95pct)}. Result: {mu.verdict.status.replace("_", " ")}.
        </>}>
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Forecast model version</th><th className="num">Site-mornings</th><th className="num">Snowy</th><th className="num">Skill</th></tr>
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
      <Block key="dev" title="The practice check" note={<>
          Practice years only, before any test season was opened. One site and its neighbours are left out per month, with a {cv.gap_days} day gap either side. A deliberately harsh check. {cv.held_out_sites} sites.
        </>}>
        <SkillTable models={cv.models} />
      </Block>,
    );
  }

  if (blocks.length === 0) {
    blocks.push(
      <Block key="none" title="No forecast scores yet" note={<>The test seasons are still sealed and the practice-year forecasts are still arriving, so no model has been graded yet.</>}>
      </Block>,
    );
  }
  return (
    <div className="wrap">
      <PageHead title={<>Every number, <span className="accent">no spin</span></>}>
        Every comparison is graded on a season the models never saw. We report likely ranges, not single numbers, and the ranges decide the result.
      </PageHead>
      <Winters />
      <section className="section">{blocks}</section>
    </div>
  );
}
