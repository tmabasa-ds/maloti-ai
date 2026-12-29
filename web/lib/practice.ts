import raw from "@/data/practice.json";
import type { Interval, Site } from "./types";

/** Shape of practice.json (schema maloti.practice-site/6), written by scripts/site/practice_summary.py from data/practice. */
export type Rival = "noaa_terrain" | "raw_forecast" | "satellite" | "no_terrain";
export type Part = "all" | "unseen_places" | "recent" | "sentinel2" | "landsat";
export type Referee = "sentinel2" | "landsat";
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
  noaa_terrain: number;
  raw_forecast: number;
  satellite: number;
  no_terrain: number;
}
export interface Practice {
  schema: "maloti.practice-site/6";
  plan: { version: string; sha256: string };
  label: { snow_fraction_min: number; clear_min: number };
  clear_share: number;
  winters: Winter[];
  months: number[];
  bands: { from_m: number; to_m: number; sites: number; clear: number; snowy: number }[];
  gain: Record<Part, Record<Rival, Gain>>;
  /** The winters of the exam: nothing from them trained the models scored in every part but `all`. */
  exam_winters: number[];
  /** Two sharper satellites. Sentinel-2 taught the snow reader on other winters. Landsat taught nothing. */
  referees: Record<Referee, { mornings: number; snowy: number; said: number; seen: number; snowy_days: number; calls: Record<"maloti" | "noaa_terrain", { called: number; right: number; caught: number }> }>;
  /** The outlook on VIIRS alone, judged by Sentinel-2: its error over today's model, and error removed from NOAA plus terrain (`noaa`), from NOAA
   *  and ECMWF averaged, both with terrain (`both`), and from NOAA's later run plus terrain when the image is from the same afternoon. */
  live: { winters: number[]; snowy_days: number; more_error: number } & Record<"noaa" | "both" | "afternoon", { removed: number; range: [number, number] }>;
  /** Storms people reported, and the share that fell in each forecast's highest 5% of days. A separate snowfall model, not the one scored above. */
  storms: { scored: number; found: Record<"maloti" | "noaa" | "height", number> };
  /** The snow record against storms people wrote down: days, and the share followed by snow at five or more sites. */
  reports: Record<"strong" | "other" | "quiet_days", { days: number; shown: number }>;
  /** Mornings with snow on over half the ground, and on how many of them NASA's Terra snow map gave a reading. */
  hidden_snow: Record<Referee, { mornings: number; terra: number }>;
  /** How well NASA's snow map and our snow reader match each sharper satellite. */
  reader: Record<Referee, Record<"current" | "repaired", { found: number; right_when_snow: number; agreement: number }>>;
  reliability: { n: number; forecast: number; observed: number }[];
  sites: { site_id: string; latitude: number; longitude: number; elevation_m: number; snowy: number }[];
}

function load(): Practice {
  const p = raw as unknown as Practice;
  if (p.schema !== "maloti.practice-site/6") throw new Error(`Unsupported practice schema ${String(p.schema)}.`);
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
