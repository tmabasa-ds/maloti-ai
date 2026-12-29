import type { Metadata } from "next";
import { Block, PageHead } from "@/components/Ui";
import { blind, REPO, utc } from "@/lib/blind";
import { practice } from "@/lib/practice";
import { record } from "@/lib/record";

const DATA: [string, string][] = [
  ["Weather forecast", "NOAA's GEFSv12 ensemble, five members: snowfall, temperature, wind and moisture for the next day"],
  ["Satellite images", "MODIS on Terra and Aqua for the past winters, and VIIRS on NOAA-20 and NOAA-21 for the live run"],
  ["Terrain", "Height, slope and the direction each site faces, from the SRTM elevation survey"],
  ["Judges", "Copernicus Sentinel-2 first, then our own satellite snow record and USGS Landsat"],
  ["Rival forecasts", "NOAA's and ECMWF's, both taught the same terrain"],
];

export const metadata: Metadata = { title: "Method" };

const GATES: Record<string, string> = {
  licence_confirmed: "Data licence confirmed",
  snow_fields_returned_for_model: "Forecast includes snow fields",
  hourly_accumulation_is_preceding_hour: "Hourly totals cover the hour before",
  accumulations_start_at_step_zero: "Forecast totals counted from the run start",
  persistence_image_available_before_issue: "Satellite image existed before the forecast",
  model_id_is_intended_product: "Correct forecast model used",
  modis_date_is_acquisition_day: "Satellite dates are capture dates",
};
const STAGES: Record<string, string> = { primary: "Main test", model_upgrade: "Second test" };

export default function RecordPage() {
  const { lock } = record;
  const hashes = Object.entries(lock.input_sha256 ?? {});
  return (
    <div className="wrap">
      <PageHead title={<>Built on the mountain, <span className="accent">tested from orbit</span></>}>
        How the model is made, what it learns from, and how it is scored.
      </PageHead>
      <section className="section">
      <Block title="The question" note="Does a model that knows the mountain give a better chance of snow on the ground tomorrow morning than the weather forecast, or the latest satellite image, alone?" />
      <Block title="What goes in">
        <div className="scroll">
          <table>
            <tbody>{DATA.map(([what, from]) => <tr key={what}><td>{what}</td><td>{from}</td></tr>)}</tbody>
          </table>
        </div>
      </Block>
      <Block title="The model" note="Boosted decision trees, a standard method for learning from many measurements at once.">
        <p className="sub">For each site the model looks at tomorrow&apos;s forecast, the last five days of satellite readings, how much snow was left and how fast it melts, what sites at the same height show, and the terrain. It then gives one number: the chance of snow on at least {Math.round(practice.label.snow_fraction_min * 100)}% of the ground within 3 km.</p>
      </Block>
      <Block title="How it is scored" note="We use the Brier score, the standard measure for forecasts given as chances. It is lowest when the chances are both confident and right.">
        <p className="sub">A model is always scored on winters it did not learn from. The rules for each round were written down before scoring from round 3 onward. The 95% ranges come from redrawing the winters, and the days within them, many times.</p>
      </Block>
      <Block title="The blind test" note={<>The winters of 2025 and 2026 were held back until the end. The question, the pass mark, the model and the code were <a className="textlink" href={`${REPO}/blob/main/docs/BLIND_TEST.md`}>written down and frozen</a> first, and <a className="textlink" href={blind.frozen.log}>logged in a public record</a>. Then both winters were opened and scored once. The model passed.</>}>
        <p className="sub">The pass mark: clearly beat NOAA&apos;s forecast with the terrain, and the satellites alone, over both winters together, on our own snow record and again with Sentinel-2 as the judge.</p>
      </Block>
      <Block title="The paper trail">
        <details>
          <summary>Human sign-offs</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Check</th><th>Signed off</th><th>Note</th></tr></thead>
              <tbody>
                {Object.entries(record.attestations).map(([k, v]) => (
                  <tr key={k}><td>{GATES[k] ?? k}</td><td>{v?.value ?? "not yet"}</td><td>{v?.note ?? ""}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        <details>
          <summary>When each test was opened</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Time (UTC)</th><th>Event</th><th>Test</th></tr></thead>
              <tbody>
                {record.ledger.length === 0 ? (
                  <>
                    <tr><td>{utc(blind.frozen.utc)}</td><td><a className="textlink" href={`${REPO}/commit/${blind.frozen.commit}`}>Model, rules and code frozen</a></td><td>Winters 2025 and 2026</td></tr>
                    <tr><td>{utc(blind.opened.utc)}</td><td><a className="textlink" href={`${REPO}/commit/${blind.opened.commit}`}>Opened and scored once</a></td><td>Winters 2025 and 2026</td></tr>
                  </>
                ) : (
                  record.ledger.map((e, i) => (
                    <tr key={i}><td>{e.utc.replace("T", " ").slice(0, 16)}</td><td>{e.event.replace(/_/g, " ")}</td><td>{STAGES[e.stage] ?? e.stage}</td></tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </details>
        <details>
          <summary>Data fingerprints</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>File</th><th>Fingerprint (SHA-256)</th></tr></thead>
              <tbody>
                {hashes.length === 0 ? (
                  <tr><td>Models of the blind test</td><td className="mono">{blind.model_sha256.slice(0, 16)}</td></tr>
                ) : (
                  hashes.map(([p, h]) => (
                    <tr key={p}><td>{p}</td><td className="mono">{h.slice(0, 16)}</td></tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </details>
        <p className="sub">Study plan v{practice.plan.version}, fingerprint {practice.plan.sha256.slice(0, 12)}. The blind test has its own rules, linked above. Every experiment is written up <a className="textlink" href="https://github.com/tmabasa-ds/maloti-ai/tree/main/docs">on GitHub</a>.</p>
      </Block>
      <Block title="Scope">
        <ul className="plain">
          <li>The model forecasts snow lying on the ground at {practice.sites.length} mountain sites, seen from space on clear mornings. It does not forecast snow depth or road conditions.</li>
          <li>All the judges so far are satellites. Checks from the ground are still to come.</li>
          <li>This is research, not travel or safety advice.</li>
        </ul>
      </Block>
      </section>
    </div>
  );
}
