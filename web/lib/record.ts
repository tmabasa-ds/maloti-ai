import raw from "@/data/record.json";
import { label, num, span } from "./format";
import type { MalotiRecord, Stage } from "./types";

/** Loaded once at build time. A record this app does not understand stops the build instead of publishing a wrong page. */
function load(): MalotiRecord {
  const rec = raw as unknown as MalotiRecord;
  if (rec.schema !== "maloti.record/1") {
    throw new Error(`Unsupported record schema ${String(rec.schema)}. This site reads maloti.record/1; update the site or re-export the record.`);
  }
  return rec;
}

export const record: MalotiRecord = load();
export const primary: Stage | undefined = record.stages.find((s) => s.role === "primary");
export const robustness: Stage | undefined = record.stages.find((s) => s.role === "robustness" && s.result);

const TITLES: Record<string, string> = {
  supported: "Terrain features show skill beyond site climatology",
  not_supported: "Terrain features are not shown to add skill beyond site climatology",
  inconclusive: "The evidence on terrain features is inconclusive",
  underpowered: "Too few snow events to judge",
};

export function headline(): { title: string; lede: string } {
  const prefix = record.synthetic ? "Synthetic run: " : "";
  const r = primary?.result;
  if (!r) {
    const t = "The test seasons are still sealed";
    return {
      title: prefix ? prefix + t[0]!.toLowerCase() + t.slice(1) : t,
      lede: "Only the development years have been analysed. Nothing has been scored on a test season, so there is no result to report yet.",
    };
  }
  const t = TITLES[r.verdict.status] ?? "Result";
  const m = r.metrics[r.candidate]!;
  return {
    title: prefix ? prefix + t[0]!.toLowerCase() + t.slice(1) : t,
    lede:
      `${r.verdict.plain} Trained on ${r.train_years.join(", ")}, scored on ${r.test_year} (${r.events_test} snow site-days). ` +
      `${label(r.candidate)}: Brier skill ${num(m.skill_vs_reference)} against the raw forecast, 95% interval ${span(m.skill_95pct)}.`,
  };
}
