import { LESOTHO } from "./border";

/** The snow map's ground: 500 m cells in UTM zone 35 south, row 0 in the north. Made by scripts/map/relief.py; the numbers are those of src/maloti/everywhere.py. */
export const G = { cell: 500, east: 547000, north: 6859000, nx: 436, ny: 564 } as const;
/** Heights are drawn this many times steeper than life. */
export const STEEP = 2.5;

/** Latitude and longitude to column and row, with fractions (transverse Mercator, good to a metre here). */
export function toCell(lat: number, lon: number): [number, number] {
  const a = 6378137, f = 1 / 298.257223563, e2 = f * (2 - f), k0 = 0.9996, ep = e2 / (1 - e2);
  const p = (lat * Math.PI) / 180, l = ((lon - 27) * Math.PI) / 180;
  const N = a / Math.sqrt(1 - e2 * Math.sin(p) ** 2), T = Math.tan(p) ** 2, C = ep * Math.cos(p) ** 2, A = l * Math.cos(p);
  const M = a * ((1 - e2 / 4 - (3 * e2 ** 2) / 64 - (5 * e2 ** 3) / 256) * p - ((3 * e2) / 8 + (3 * e2 ** 2) / 32 + (45 * e2 ** 3) / 1024) * Math.sin(2 * p)
    + ((15 * e2 ** 2) / 256 + (45 * e2 ** 3) / 1024) * Math.sin(4 * p) - ((35 * e2 ** 3) / 3072) * Math.sin(6 * p));
  const E = 500000 + k0 * N * (A + ((1 - T + C) * A ** 3) / 6 + ((5 - 18 * T + T * T + 72 * C - 58 * ep) * A ** 5) / 120);
  const S = 1e7 + k0 * (M + N * Math.tan(p) * ((A * A) / 2 + ((5 - T + 9 * C + 4 * C * C) * A ** 4) / 24 + ((61 - 58 * T + T * T + 600 * C - 330 * ep) * A ** 6) / 720));
  return [(E - G.east) / G.cell, (G.north - S) / G.cell];
}

export const PLACES = [
  { name: "Afriski", at: toCell(-28.823, 28.728), side: "left" },
  { name: "The Amphitheatre", at: toCell(-28.752, 28.894), side: "right" },
  { name: "Thabana Ntlenyana", at: toCell(-29.467, 29.267), side: "right" },
  { name: "Ben Macdhui", at: toCell(-30.63, 27.93), side: "right" },
] as const;

/** The border in steps of about one cell, so that it follows the ground. Null where it leaves the map. */
export const BORDER: ([number, number] | null)[] = (() => {
  const out: ([number, number] | null)[] = [];
  for (let i = 0; i < LESOTHO.length; i++) {
    const [x0, y0] = toCell(LESOTHO[i]![1], LESOTHO[i]![0]), next = LESOTHO[(i + 1) % LESOTHO.length]!;
    const [x1, y1] = toCell(next[1], next[0]);
    const n = Math.max(1, Math.ceil(Math.hypot(x1 - x0, y1 - y0)));
    for (let k = 0; k < n; k++) {
      const x = x0 + ((x1 - x0) * k) / n, y = y0 + ((y1 - y0) * k) / n;
      out.push(x > 1 && y > 1 && x < G.nx - 2 && y < G.ny - 2 ? [x, y] : null);
    }
  }
  return out;
})();
