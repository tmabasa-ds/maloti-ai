// Draws the app icons (mountain mark) as PNGs, so the repository needs no binary files.
// Runs in `prebuild`; writes app/icon.png, app/apple-icon.png and public/icons/*.png.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { deflateSync } from "node:zlib";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const BG = [20, 32, 43];
const SNOW = [232, 237, 242];
const CAP = [143, 183, 224];
// Shapes on a 512 grid.
const MOUNTAIN = [[61, 390], [205, 153], [276, 265], [327, 194], [451, 390]];
const PEAK = [[174, 204], [205, 153], [236, 210], [205, 190]];

function inside(pts, x, y) {
  let c = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}

const CRC = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});
function crc32(buf) {
  let c = 0xffffffff;
  for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type), data]);
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td));
  return Buffer.concat([len, td, crc]);
}

function draw(size, scale) {
  // scale shrinks the mark around the centre (maskable icons need a safe zone).
  const ss = 4, raw = Buffer.alloc((size * 3 + 1) * size);
  const map = (pts) => pts.map(([x, y]) => [256 + (x - 256) * scale, 271 + (y - 271) * scale]);
  const m = map(MOUNTAIN), p = map(PEAK);
  for (let y = 0; y < size; y++) {
    raw[y * (size * 3 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      const acc = [0, 0, 0];
      for (let sy = 0; sy < ss; sy++) for (let sx = 0; sx < ss; sx++) {
        const gx = ((x + (sx + 0.5) / ss) * 512) / size, gy = ((y + (sy + 0.5) / ss) * 512) / size;
        const col = inside(p, gx, gy) ? CAP : inside(m, gx, gy) ? SNOW : BG;
        acc[0] += col[0]; acc[1] += col[1]; acc[2] += col[2];
      }
      const o = y * (size * 3 + 1) + 1 + x * 3;
      for (let k = 0; k < 3; k++) raw[o + k] = Math.round(acc[k] / (ss * ss));
    }
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr[8] = 8; ihdr[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]);
}

const out = [
  ["app/icon.png", 512, 1], ["app/apple-icon.png", 180, 1],
  ["public/icons/icon-192.png", 192, 1], ["public/icons/icon-512.png", 512, 1],
  ["public/icons/maskable-512.png", 512, 0.72],
];
for (const [file, size, scale] of out) {
  const path = resolve(root, file);
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, draw(size, scale));
}
console.log(`Drew ${out.length} icons.`);
