import raw from "@/data/practice.json";
import type { Interval, Site } from "./types";

/** Shape of practice.json (schema maloti.practice-site/2), written by scripts/site/practice_summary.py from data/practice. */
export type Rival = "raw_forecast" | "satellite" | "no_terrain" | "seasonal";
export type Part = "all" | "unseen_places" | "recent" | "sentinel2";
export interface Gain {
  /** Share of the rival's forecast error (Brier) that the Maloti model removes. */
  removed: number;
  range: Interval;
  better: number;
  winters: number;
}
export interface Winter {
  year: number;
  clear: number;
  snowy: number;
  spells: number;
  raw_forecast: number;
  satellite: number;
  no_terrain: number;
}
export interface Practice {
  schema: "maloti.practice-site/2";
  plan: { version: string; sha256: string };
  label: { ndsi_min: number; snow_fraction_min: number; clear_min: number };
  clear_share: number;
  winters: Winter[];
  months: number[];
  bands: { from_m: number; to_m: number; sites: number; clear: number; snowy: number }[];
  gain: Record<Part, Record<Rival, Gain>>;
  /** How the model did against Sentinel-2, a sharper satellite it was never trained on. */
  referee: { mornings: number; snowy: number; said: number; seen: number };
  reliability: { n: number; forecast: number; observed: number }[];
  sites: { site_id: string; latitude: number; longitude: number; elevation_m: number; snowy: number }[];
}

function load(): Practice {
  const p = raw as unknown as Practice;
  if (p.schema !== "maloti.practice-site/2") throw new Error(`Unsupported practice schema ${String(p.schema)}.`);
  return p;
}

export const practice: Practice = load();
export const MONTHS = ["May", "June", "July", "August", "September"] as const;
export const FIRST = practice.winters[0]!.year;
export const LAST = practice.winters[practice.winters.length - 1]!.year;
export const SNOWY = practice.winters.reduce((a, w) => a + w.snowy, 0);
export const CLEAR = practice.winters.reduce((a, w) => a + w.clear, 0);
export const SPELLS = practice.winters.reduce((a, w) => a + w.spells, 0);
/** The development sites in the shape the maps read. */
export const SITES: Site[] = practice.sites.map((s) => ({ ...s, development_events: s.snowy, rows: null }));
