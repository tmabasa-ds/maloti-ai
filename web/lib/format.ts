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

/** 0.241 as "+24%", or "24%" without the sign. Shows one decimal below 10%. */
export function pct(x: number, sign = true): string {
  const v = Math.abs(x) * 100, body = v < 9.95 && v >= 0.05 ? v.toFixed(1).replace(/\.0$/, "") : v.toFixed(0);
  return `${x < 0 && body !== "0" ? MINUS : sign && body !== "0" ? "+" : ""}${body}%`;
}

export const count = (n: number): string => n.toLocaleString("en-GB");

export function span(iv: Interval | null | undefined, nd = 3): string {
  return iv ? `${num(iv[0], nd)} to ${num(iv[1], nd)}` : "n/a";
}
