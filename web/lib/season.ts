/** The daily forecast: where it is published and when it means anything. */
export const LATEST = "https://raw.githubusercontent.com/tmabasa-ds/maloti-ai/live/latest.json";

/** Tomorrow's snow map, written each afternoon from May to September by .github/workflows/map.yml to the branch `map`. */
export const MAP_BRANCH = "https://raw.githubusercontent.com/tmabasa-ds/maloti-ai/map";

export const sastDay = (now: Date) => now.toLocaleDateString("en-CA", { timeZone: "Africa/Johannesburg" });

/** The model is built for May to September and scored from May 2027, so before then and each summer no numbers are shown. */
export const inSeason = (now: Date) => {
  const d = sastDay(now);
  return d >= "2027-05-01" && d.slice(5, 7) >= "05" && d.slice(5, 7) <= "09";
};

/** The year the forecasts next start. */
export const returns = (now: Date) => {
  const [y, m] = sastDay(now).split("-").map(Number) as [number, number, number];
  return Math.max(2027, m > 9 ? y + 1 : y);
};
