import type { Metadata } from "next";
import { ForestChart, ReliabilityChart } from "@/components/Charts";
import { PracticeCloud, PracticeError, PracticeLimits, PracticeProcess, PracticeScores, PracticeTests, PracticeWinters } from "@/components/Practice";
import { Block, PageHead, Section, SkillTable } from "@/components/Ui";
import { ScoreTable, type Judged } from "@/components/Live";
import { Snowfall, SnowfallDetail } from "@/components/Snowfall";
import { Ridges } from "@/components/Verdict";
import replay from "@/data/live_replay.json";
import { label, num, span } from "@/lib/format";
import { primary, robustness } from "@/lib/record";

export const metadata: Metadata = { title: "Results", description: "How the Maloti Earth snow model scored against the forecasts of NOAA and ECMWF, including a blind test on the winters of 2025 and 2026." };

export default function Evidence() {
  const pr = primary?.result;
  const mu = robustness?.result;
  const blocks = [];

  if (pr) {
    const v = pr.verdict;
    if (v.checks.length) {
      blocks.push(
        <Block key="checks" title="The three tests" note={<>The terrain model needs to pass all three.</>}>
          <Ridges checks={v.checks} />
          <p className="sub">
            For context, not a pass mark: a model that simply learns each site’s habit (how often it tends to hold snow) differs from the terrain model by {span(v.context.terrain_vs_site_effects, 4)} in forecast error.
            Learning each site’s habit is more flexible than four terrain measures, so it can win without the terrain idea being wrong.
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

  return (
    <div className="wrap">
      <PageHead title="Results">
        For each of 97 sites, two chances: that <a className="textlink" href="#snowfall">fresh snow falls</a>, and that snow is on the ground the next morning. For snow on the ground, in a blind test on the winters of 2025 and 2026, the model made about half the error of NOAA’s and ECMWF’s forecasts, with both taught the same terrain.
      </PageHead>
      {blocks.length > 0 && <section className="section">{blocks}</section>}
      <PracticeScores />
      <Snowfall />
      <Section title={<>For <span className="accent">scientists</span></>} intro="Open any line for the methods, the further tests and the data behind the figures above.">
        <div className="folds">
          <details>
            <summary>How the error is measured, and the blind test</summary>
            <PracticeError />
          </details>
          <details>
            <summary>Snowfall: error scores and the second record</summary>
            <SnowfallDetail />
          </details>
          <details>
            <summary>Further tests: days ahead, new places, months, stated chances</summary>
            <PracticeTests />
        <Block title="The live program on 2023 and 2024" note="Every afternoon of these two development winters was run through the program that makes the daily forecast, with models that learned from winters up to 2022 and the two satellites it uses now, NOAA-20 and NOAA-21.">
          <ScoreTable s={{ ...replay.cover, over: { noaa: replay.cover.over.noaa, satellite: replay.cover.over.satellite } } as unknown as Judged} />
          <p className="sub" style={{ marginTop: 18 }}>Snow on the ground, judged by Sentinel-2 on {replay.cover.snowy_days} days with snow.</p>
        </Block>
          </details>
          <details>
            <summary>How the forecast is made</summary>
            <PracticeProcess />
            <PracticeCloud />
          </details>
          <details>
            <summary>Snow by elevation and month</summary>
            <PracticeWinters />
          </details>
        </div>
      </Section>
      <PracticeLimits />
    </div>
  );
}
