// Builds the real elevation grids in public/dem/ from AWS Terrain Tiles (Mapzen terrarium PNGs,
// SRTM over southern Africa). Runs before every build; needs network access to s3.amazonaws.com.
// Grids: little-endian uint16 metres, row 0 = north, bilinear resampled from a zoom-level mosaic.
import { mkdirSync, writeFileSync, existsSync } from "node:fs";
import { inflateSync } from "node:zlib";

const GRIDS = [
  { name: "region", south: -30.7, west: 27.5, north: -28.3, east: 29.95, z: 9, w: 288, h: 320 },
];

function decodePng(buf) {
  let p = 8, w = 0, h = 0, ct = 0, idat = [];
  while (p < buf.length) {
    const len = buf.readUInt32BE(p), type = buf.toString("ascii", p + 4, p + 8), data = buf.subarray(p + 8, p + 8 + len);
    if (type === "IHDR") { w = data.readUInt32BE(0); h = data.readUInt32BE(4); if (data[8] !== 8 || data[12] !== 0) throw new Error("unsupported png"); ct = data[9]; }
    else if (type === "IDAT") idat.push(data);
    else if (type === "IEND") break;
    p += 12 + len;
  }
  const bpp = { 2: 3, 6: 4 }[ct];
  if (!bpp) throw new Error(`png colour type ${ct}`);
  const raw = inflateSync(Buffer.concat(idat)), stride = w * bpp, out = Buffer.alloc(h * stride);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], src = y * (stride + 1) + 1, dst = y * stride;
    for (let x = 0; x < stride; x++) {
      const a = x >= bpp ? out[dst + x - bpp] : 0, b = y ? out[dst - stride + x] : 0, c = x >= bpp && y ? out[dst - stride + x - bpp] : 0;
      let v = raw[src + x];
      if (f === 1) v += a; else if (f === 2) v += b; else if (f === 3) v += (a + b) >> 1;
      else if (f === 4) { const pp = a + b - c, pa = Math.abs(pp - a), pb = Math.abs(pp - b), pc = Math.abs(pp - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? b : c; }
      out[dst + x] = v & 255;
    }
  }
  const m = new Float64Array(w * h);
  for (let i = 0; i < w * h; i++) m[i] = out[i * bpp] * 256 + out[i * bpp + 1] + out[i * bpp + 2] / 256 - 32768;
  return { w, h, m };
}

const tileXY = (lat, lon, z) => {
  const n = 2 ** z, r = (lat * Math.PI) / 180;
  return [((lon + 180) / 360) * n, ((1 - Math.asinh(Math.tan(r)) / Math.PI) / 2) * n];
};

async function grid(g) {
  const [xa, ya] = tileXY(g.north, g.west, g.z), [xb, yb] = tileXY(g.south, g.east, g.z);
  const tx0 = Math.floor(xa), ty0 = Math.floor(ya), tx1 = Math.floor(xb), ty1 = Math.floor(yb);
  const tiles = new Map();
  await Promise.all(
    Array.from({ length: (tx1 - tx0 + 1) * (ty1 - ty0 + 1) }, async (_, k) => {
      const tx = tx0 + (k % (tx1 - tx0 + 1)), ty = ty0 + Math.floor(k / (tx1 - tx0 + 1));
      const url = `https://s3.amazonaws.com/elevation-tiles-prod/terrarium/${g.z}/${tx}/${ty}.png`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`${url}: ${res.status}`);
      tiles.set(`${tx}/${ty}`, decodePng(Buffer.from(await res.arrayBuffer())).m);
    }),
  );
  const px = (gx, gy) => {
    const tx = Math.floor(gx / 256), ty = Math.floor(gy / 256);
    return tiles.get(`${tx}/${ty}`)[(gy - ty * 256) * 256 + (gx - tx * 256)];
  };
  // Crop window in mosaic pixels, matching the Python prototype (integer crop, then bilinear resize).
  const cx0 = Math.floor((xa - tx0) * 256) + tx0 * 256, cy0 = Math.floor((ya - ty0) * 256) + ty0 * 256;
  const cw = Math.floor((xb - tx0) * 256) + tx0 * 256 - cx0, ch = Math.floor((yb - ty0) * 256) + ty0 * 256 - cy0;
  const out = new Uint16Array(g.w * g.h);
  for (let j = 0; j < g.h; j++) for (let i = 0; i < g.w; i++) {
    const sx = Math.min(cw - 1, Math.max(0, ((i + 0.5) * cw) / g.w - 0.5)), sy = Math.min(ch - 1, Math.max(0, ((j + 0.5) * ch) / g.h - 0.5));
    const x0 = Math.floor(sx), y0 = Math.floor(sy), x1 = Math.min(x0 + 1, cw - 1), y1 = Math.min(y0 + 1, ch - 1), ax = sx - x0, ay = sy - y0;
    const v = (px(cx0 + x0, cy0 + y0) * (1 - ax) + px(cx0 + x1, cy0 + y0) * ax) * (1 - ay) + (px(cx0 + x0, cy0 + y1) * (1 - ax) + px(cx0 + x1, cy0 + y1) * ax) * ay;
    out[j * g.w + i] = Math.max(0, Math.min(65535, Math.round(v)));
  }
  return Buffer.from(out.buffer);
}

mkdirSync("public/dem", { recursive: true });
for (const g of GRIDS) {
  const file = `public/dem/${g.name}.bin`;
  try {
    writeFileSync(file, await grid(g));
    console.log(`Built ${file} (${g.w}x${g.h}) from terrarium z${g.z}.`);
  } catch (e) {
    if (existsSync(file)) console.warn(`Could not refresh ${file}, keeping the existing one: ${e.message}`);
    else { console.error(`Could not build ${file}: ${e.message}`); process.exitCode = 1; }
  }
}
