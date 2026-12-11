import type { Interval } from "./types";

const MINUS = "\u2212";

export const LABELS: Record<string, string> = {
  seasonal: "Time of year only",
  raw_calibrated: "Weather forecast alone",
  weather_only: "Weather-only model",
  weather_site_effects: "Weather plus each site's habit",
  terrain_logistic: "Terrain model",
  terrain_boosting: "Terrain model, boosted trees",
  raw_binary: "Forecast of 1 cm or more",
};

export const STATE_TEXT: Record<string, string> = {
  pass: "Passes",
  inconclusive: "Inconclusive",
  worse: "Worse",
  unavailable: "Unavailable",
};

export const label = (name: string): string => LABELS[name] ?? name;

export function num(x: number | null | undefined, nd = 3, sign = true): string {
  if (x === null || x === undefined) return "n/a";
  if (Number(x.toFixed(nd)) === 0) return (0).toFixed(nd);
  const s = sign ? (x >= 0 ? "+" : "-") + Math.abs(x).toFixed(nd) : x.toFixed(nd);
  return s.replace("-", MINUS);
}

export function span(iv: Interval | null | undefined, nd = 3): string {
  return iv ? `${num(iv[0], nd)} to ${num(iv[1], nd)}` : "n/a";
}
