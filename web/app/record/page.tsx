import type { Metadata } from "next";
import { Block, PageHead } from "@/components/Ui";
import { practice } from "@/lib/practice";
import { record } from "@/lib/record";

/** Every round of model building, kept with its misses. From the results files in docs. */
const ROUNDS: [string, string, string][] = [
  ["1 and 2", "Forecast and terrain, then the last satellite look added", "Published on 28 December 2026"],
  ["3", "A looser snow rule, Aqua, and what happened since the last look", "Published on 28 December 2026"],
  ["4", "A reader for snow hidden under the cloud marking", "Not accepted"],
  ["5", "How much snow was left and how fast it melts", "Missed one of four checks"],
  ["6", "The last five days, one by one", "Missed one of four checks, by 0.02 points"],
  ["7", "Readings from sites at the same height", "Met all four, now on this site"],
  ["8", "New satellites in place of Terra and Aqua, and a neural network", "New satellites missed one of two checks. Network missed one of four"],
  ["9", "A snow reader for the new satellites, taught on more mornings", "Met both checks, with a small gain on winters already used"],
  ["Snowfall 1", "A separate model for fresh snowfall", "Missed one of five checks, then missed its mark on reported storms"],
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
      <PageHead title={<>Written down <span className="accent">before we look</span></>}>
        The question, the pass mark and the data go into a written plan before the blind test. The plan is still a draft, and nothing is locked yet. This page is the paper trail.
      </PageHead>
      <section className="section">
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
                  <tr><td colSpan={3}>The test winters, 2025 and 2026, have not been opened.</td></tr>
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
                  <tr><td colSpan={2}>Not locked yet.</td></tr>
                ) : (
                  hashes.map(([p, h]) => (
                    <tr key={p}><td>{p}</td><td className="mono">{h.slice(0, 16)}</td></tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </details>
        <details>
          <summary>The question and the pass mark</summary>
          <p>Does a model that knows the mountain give a better chance of snow on the ground tomorrow morning than the forecast or the last satellite picture alone?</p>
          <p className="sub">The draft pass mark: clearly beat NOAA's forecast plus the terrain, and the satellites alone, over the test winters of 2025 and 2026 together. It must do so on our own snow record and again with Sentinel-2 as the judge. Landsat is always reported too. It can still change until the plan is locked.</p>
        </details>
        <p className="sub">Current study plan v{practice.plan.version}, fingerprint {practice.plan.sha256.slice(0, 12)}. The draft pass mark and the new rule for what counts as snow are not in it yet.</p>
      </Block>
      <Block title="Every round we ran" note="All on winters we had already studied, rounds 1 to 7 within two days. Rounds 3 to 7 had their rules written down before they were scored. With this many tries, some of the gain could be luck. That is why the blind test matters.">
        <div className="scroll">
          <table>
            <thead><tr><th>Round</th><th>What we tried</th><th>What happened</th></tr></thead>
            <tbody>{ROUNDS.map(([n, what, out]) => <tr key={n}><td>{n}</td><td>{what}</td><td>{out}</td></tr>)}</tbody>
          </table>
        </div>
      </Block>
      <Block title="What this can&apos;t tell you">
        <ul className="plain">
          <li>It grades snow cover seen from space on clear mornings. Not snowfall, not depth, not whether a road is safe. On the day a storm arrives, our snowfall model is no better than NOAA.</li>
          <li>The likely ranges come from redrawing winters, and days within them. A few big storms drive them, so read them as a guide.</li>
          <li>Forecasts up to 2019 are NOAA's later re-runs of past weather, not the ones people saw on the day. From 2021 they are the real ones.</li>
          <li>NASA ended new observations from Terra, the main satellite behind the snow record, on 1 December 2026. Aqua is expected to follow around September 2027. A daily forecast will need VIIRS. The model has been tested on it for two winters only, 2023 and 2024.</li>
          <li>Every judge is a satellite, and they all find snow in much the same way. No station or person has checked our sites on the ground.</li>
          <li>{practice.sites.length} sites in one region say little about other mountains until tested there.</li>
          <li>This is research. The daily run is a rehearsal until 1 May 2027, and nothing here is travel or safety advice.</li>
        </ul>
      </Block>
      </section>
    </div>
  );
}
