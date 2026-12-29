# Round 9: results

Rule, committed first: `docs/ROUND_9_DESIGN.md`. Numbers: `data/practice/round9.json`. Winters 2023 and 2024, one look. 2025 and 2026 were not read.

**The better taught VIIRS reader met both conditions and replaces the round 8 one.** The gain is small, and it comes from the two winters that showed the weakness, so it is a reason to use it and not proof.

| | Round 8 reader | Round 9 reader |
|---|---|---|
| Snowy mornings found (486, Sentinel-2) | 50% | **55%** |
| Bare mornings read as snow | 0.3% | 0.4% |
| Error, VIIRS alone (Sentinel-2) | 0.0256 | **0.0247** (`alike` on Terra and Aqua: 0.0249) |
| Error, afternoon outlook (Sentinel-2) | 0.0214 | **0.0209** |

- The step from one reader to the other is not clear on its own: 3.5% [-2.9, 11.4] less error on VIIRS alone and 2.1% [-3.1, 7.1] in the afternoon outlook.
- On Sentinel-2, VIIRS alone is now level with today's model on Terra and Aqua: 1.0% [-17, 16] less error. On our own record it still has 10% more.
- Against NOAA and ECMWF averaged together, VIIRS alone leads by 24% [-0.5, 55] on Sentinel-2. **Still not clear**, and this was a second try. On our own record it is clear, 32% [22, 45].
- The afternoon outlook has 38% [7, 67] less error than NOAA with terrain on its later run, and 49% [35, 60] on our own record.

The errors here differ a little from `docs/ROUND_8_RESULTS.md` for the afternoon because only mornings with an ECMWF forecast are kept.
