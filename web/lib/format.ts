import type { Interval } from "./types";

const MINUS = "\u2212";

export const LABELS: Record<string, string> = {
  seasonal: "Season only",
  raw_calibrated: "Raw forecast (reference)",
  weather_only: "Weather only",
  weather_site_effects: "Weather and site intercepts",
  terrain_logistic: "Terrain, logistic",
  terrain_boosting: "Terrain, boosting",
  raw_binary: "Raw 1 cm threshold",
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
