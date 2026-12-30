# How many days ahead can we call snow? Results

Rules, committed before any score beyond one day ahead: `docs/LEAD_TIMES_DESIGN.md` (commit `e6667cf`). Scores: `data/practice/leads.json`, workflow run 52720681958, run once. Every chance is in `data/leads/`.

**Snow on the ground: five days ahead, the longest lead tested, meets the rule. New snow on bare ground: only one day ahead does.** Not a blind test: all six winters had been scored before.

## All mornings
17,313 clear site-mornings on Sentinel-2, 2,724 with snow, 2021 to 2026. The same mornings at every lead.

| Days ahead | Error removed from a guess by season and terrain | Less error than NOAA with terrain | Than ECMWF with terrain | Than satellites alone | Right at 50% or more | Snow found |
|---|---|---|---|---|---|---|
| 1 | 71% | 49% [39, 57] | 48% [39, 55] | 41% [29, 52] | 87% | 81% |
| 2 | 66% | 42% [31, 50] | 40% [29, 49] | 43% [32, 53] | 85% | 78% |
| 3 | 65% | 38% [29, 45] | 41% [33, 47] | 47% [36, 57] | 85% | 75% |
| 4 | 57% | 29% [20, 37] | 30% [22, 37] | 41% [32, 49] | 87% | 64% |
| 5 | 52% | 24% [15, 33] | 24% [14, 33] | 39% [29, 48] | 87% | 58% |

On our own snow record (42,150 mornings, 4,634 with snow) the lead over NOAA with terrain goes from 58% to 26%, and over ECMWF from 54% to 23%. All ranges there are above zero too.

## New snow
Mornings at sites that were bare at the last clear look that even the five-day outlook had: 13,112 on Sentinel-2, 1,216 with snow.

| Days ahead | Less error than a guess by season and terrain | Than NOAA with terrain | Than ECMWF with terrain | Right at 50% or more | New snow found |
|---|---|---|---|---|---|
| 1 | 70% | 31% [18, 45] | 37% [23, 49] | 86% | 77% |
| 2 | 62% | 15% [0, 30] | 21% [3, 35] | 81% | 72% |
| 3 | 60% | 13% [4, 23] | 27% [16, 37] | 81% | 70% |
| 4 | 49% | 2% [-9, 11] | 13% [1, 23] | 82% | 53% |
| 5 | 42% | -1% [-6, 4] | 6% [-8, 18] | 84% | 45% |

Two days ahead misses the rule by a hair: the low end of the range against NOAA is just below zero. Three days ahead meets it, but the rule asks for every shorter lead too. From four days on, our model is no better at new snow than NOAA's forecast taught the terrain. It still finds about half of it.

## How to read it
- The long lead on all mornings comes mostly from knowing what already lies, from satellites, and how it will melt. For storms still to come, day four and five rest on the weather forecast alone.
- **Chances are too cautious further out.** On Sentinel-2 the average chance is 95% of what was seen one day ahead and 73% five days ahead (61% for new snow). When it says snow it is right. It misses more.
- This is snow on the ground at 97 sites, not how much falls.
- ECMWF's rival learned from nine other winters, later ones included. It has no wind or moisture.

## Checks
- The one-day chances agree with the published round 7 result on 2021 to 2024 (correlation 0.998, error on Sentinel-2 0.0316 against 0.0315).
- Tests (`tests/test_leads.py`) change the forecast after the target morning, and the next day's run, and confirm that no chance moves.
- `scripts/data/leads_attack.py`: with ranges that draw winters and then days, every lead on all mornings stays above zero on both judges, by as little as 2% against NOAA on Sentinel-2 five days ahead. Without its best three weeks the five-day lead is 18% over NOAA and 20% over ECMWF.
- By winter, five days ahead: level with NOAA (within 3%) in 2023, 2024 and 2026, and ahead by 16 to 43% in 2021, 2022 and 2025. Against ECMWF it was behind in 2026 (-6%).

## Next
The daily run still gives one day ahead. It uses other satellites (VIIRS) than this test (Terra and Aqua, which have stopped), so longer leads need teaching and checking there before they go live.
