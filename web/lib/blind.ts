import raw from "@/data/blind.json";
import type { Interval } from "./types";

/** Shape of blind.json (schema maloti.blind-site/1), written by scripts/site/blind_summary.py from data/practice/blind_test.json. */
interface Gain {
  /** Share of the rival's forecast error (Brier) that the Maloti model removes. */
  removed: number;
  range: Interval;
}
interface Judge {
  mornings: number;
  snowy: number;
  snowy_days: number;
  gain: Record<"noaa_terrain" | "satellite" | "raw_forecast" | "ecmwf", Gain>;
  calls: Record<"maloti" | "noaa_terrain", { called: number; right: number; caught: number }>;
  error: Record<"maloti" | "noaa_terrain", number>;
  winters: Record<"2025" | "2026", { snowy: number; noaa_terrain: number }>;
}
export interface Blind {
  schema: "maloti.blind-site/1";
  verdict: "passed" | "failed" | "not shown" | "cannot decide";
  model_sha256: string;
  frozen: { utc: string; commit: string; log: string };
  opened: { utc: string; commit: string };
  judges: Record<"own_record" | "sentinel2" | "landsat", Judge>;
}

function load(): Blind {
  const b = raw as unknown as Blind;
  if (b.schema !== "maloti.blind-site/1") throw new Error(`Unsupported blind test schema ${String(b.schema)}.`);
  // The pages say the test was passed. If that ever changes, the build stops instead of publishing a wrong page.
  if (b.verdict !== "passed") throw new Error("The pages say the blind test was passed, and the record does not.");
  return b;
}

export const blind: Blind = load();
export const REPO = "https://github.com/tmabasa-ds/maloti-ai";
export const utc = (t: string) => `${new Date(t).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" })}, ${t.slice(11, 16)} UTC`;
