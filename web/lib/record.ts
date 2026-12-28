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
  supported: "The terrain helps",
  not_supported: "The terrain does not help",
  inconclusive: "Too close to call",
  underpowered: "Too few snow days to judge",
};

export function headline(): { title: string; lede: string } {
  const r = primary?.result;
  if (!r) {
    const t = "The test seasons are still sealed";
    return {
      title: t,
      lede: "Only the development years have been analysed. No test season has been opened, so there is no result yet.",
    };
  }
  const t = TITLES[r.verdict.status] ?? "Result";
  const m = r.metrics[r.candidate]!;
  return {
    title: t,
    lede:
      `Learned from ${r.train_years.join(", ")}, graded on ${r.test_year} (${r.events_test} snowy site-mornings). ` +
      `${label(r.candidate)}: skill ${num(m.skill_vs_reference)} against the weather forecast alone, range ${span(m.skill_95pct)}.`,
  };
}
