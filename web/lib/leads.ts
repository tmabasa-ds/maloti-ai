import raw from "@/data/leads.json";
import type { Interval } from "./types";

/** Shape of leads.json (schema maloti.leads-site/1), written by scripts/site/leads_summary.py from data/practice/leads.json. Judged by Sentinel-2. */
export type Source = "maloti" | "noaa_terrain" | "ecmwf" | "satellite";
export interface Lead {
  days: number;
  /** Share of the error of a guess from height, slope and time of year that each removes. */
  gain: Record<Source, number>;
  over: Record<"noaa_terrain" | "ecmwf", { removed: number; range: Interval }>;
  right: number;
  caught: number;
}
interface Kind { mornings: number; snowy: number; leads: Lead[] }
export interface Leads { schema: "maloti.leads-site/1"; winters: [number, number]; days_ahead_passed: number; all: Kind; new_snow: Kind }

function load(): Leads {
  const l = raw as unknown as Leads;
  if (l.schema !== "maloti.leads-site/1") throw new Error(`Unsupported lead time schema ${String(l.schema)}.`);
  // The Results page says five days. If the record ever says otherwise, the build stops.
  if (l.days_ahead_passed !== 5) throw new Error("The page says the model holds up five days ahead, and the record does not.");
  return l;
}

export const leads: Leads = load();
