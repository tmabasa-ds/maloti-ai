import type { Metadata } from "next";
import { Block, PageHead } from "@/components/Ui";
import { practice } from "@/lib/practice";
import { record } from "@/lib/record";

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
          <p className="sub">The draft pass mark: beat both NOAA's own snow forecast and the last clear satellite picture, clearly, over the test winters of 2025 and 2026 together. It can still change until the plan is locked.</p>
        </details>
        <p className="sub">Current study plan v{practice.plan.version}, fingerprint {practice.plan.sha256.slice(0, 12)}. The draft pass mark and the new rule for what counts as snow are not in it yet.</p>
      </Block>
      <Block title="What this can&apos;t tell you">
        <ul className="plain">
          <li>It grades snow cover seen from space on clear mornings. Not snowfall, not depth, not whether a road is safe.</li>
          <li>The likely ranges come from resampling whole winters. A few big storms drive them, so read them as a guide.</li>
          <li>Forecasts up to 2019 are NOAA's later re-runs of past weather, not the ones people saw on the day. From 2021 they are the real ones.</li>
          <li>NASA ended new observations from Terra, the satellite behind the snow record, on 1 December 2026. A daily forecast will need a newer satellite, checked against this one.</li>
          <li>{practice.sites.length} sites in one region say little about other mountains until tested there.</li>
          <li>This is research. There is no daily forecast yet, and nothing here is travel or safety advice.</li>
        </ul>
      </Block>
      </section>
    </div>
  );
}
