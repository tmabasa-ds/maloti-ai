"""The map's ground for the website: heights for the 3D shape and a shaded picture of the land. Nothing here depends on snow.

    python scripts/map/relief.py --work W
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, uniform_filter

OUT = Path(__file__).resolve().parents[2] / "web" / "public" / "map"
FINE_M = 100


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args()
    with np.load(a.work / "relief.npz") as f:
        z = f["z"].astype("float32")
    OUT.mkdir(parents=True, exist_ok=True)
    k = 5
    h = z.reshape(z.shape[0] // k, k, z.shape[1] // k, k).mean((1, 3))
    np.round(h).astype("<u2").tofile(OUT / "height.bin")
    dy, dx = np.gradient(z, FINE_M)
    up = 2.2  # relief drawn steeper than life, for light only
    n = np.stack([-dx * up, dy * up, np.ones_like(z)])
    n /= np.linalg.norm(n, axis=0)

    def light(az, alt):
        t, s = np.radians(az), np.radians(alt)
        return np.clip(n[0] * np.sin(t) * np.cos(s) + n[1] * np.cos(t) * np.cos(s) + n[2] * np.sin(s), 0, 1)
    shade = 0.66 * light(315, 38) + 0.2 * light(20, 50) + 0.14 * light(250, 50)
    hollow = np.zeros_like(z)  # deep valleys get less of the sky
    for r in (8, 24, 60):
        hollow += np.clip((uniform_filter(z, 2 * r + 1) - z) / (r * FINE_M) * 2.4, -0.35, 1) / 3
    v = gaussian_filter(np.clip(shade * (1 - 0.75 * hollow), 0, 1), 0.6)
    lo, hi = np.quantile(v, [0.002, 0.998])
    Image.fromarray((np.clip((v - lo) / (hi - lo), 0, 1) * 255).astype("uint8")).resize((z.shape[1] * 3 // 4, z.shape[0] * 3 // 4), Image.LANCZOS).save(OUT / "relief.webp", quality=72, method=6)
    for f in OUT.iterdir():
        print(f.name, f.stat().st_size // 1000, "kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
