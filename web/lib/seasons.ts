import raw from "@/data/seasons.json";

/** Shape of seasons.json (schema maloti.seasons/1), written by scripts/site/seasons_summary.py from the committed MODIS labels. */
export interface Season {
  year: number;
  site_days: number;
  clear: number;
  events: number;
  event_dates: number;
  events_ndsi10: number;
  by_month: Record<string, number>;
}
export interface SeasonSite {
  site_id: string;
  elevation_m: number;
  latitude: number;
  longitude: number;
  events: Record<string, number>;
}
export interface Seasons {
  schema: "maloti.seasons/1";
  generated_utc: string;
  protocol_version: string;
  label: { ndsi_min: number; snow_fraction_min: number; clear_min: number; months: [number, number]; source: string };
  power_min_events: number;
  seasons: Season[];
  sites: SeasonSite[];
  event_days: { date: string; sites: string[] }[];
  forecasts: { months_total: number; months_in: number; months: Record<string, boolean>; checked_utc: string } | null;
}

function load(): Seasons {
  const s = raw as unknown as Seasons;
  if (s.schema !== "maloti.seasons/1") throw new Error(`Unsupported seasons schema ${String(s.schema)}.`);
  return s;
}

export const seasons: Seasons = load();
export const MONTHS = ["May", "June", "July", "August", "September"] as const;
