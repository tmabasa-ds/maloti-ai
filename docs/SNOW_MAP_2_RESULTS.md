# The snow map's second step, version 2: results

Rules, code and model, committed before any score: `docs/SNOW_MAP_2_DESIGN.md` (commit `950570d`). Scored once on 1 January 2027: `data/map/second.json`.

**All four rules are met, and the map now uses version 2.** Not a blind test: the winters 2025 and 2026 had been used before, and the fault this repairs was seen in them. Nothing was taught or chosen on them.

7.3 million clear squares at 1,800 m or more, 134 mornings, 307,125 squares white.

| | Version 2 | Version 1 | Last clear picture |
|---|---|---|---|
| Error version 2 removes | | 46% (36 to 54%) | 53% (44 to 59%) |
| In 2025, in 2026 | | 50%, 41% | 46%, 59% |
| Right at 50% or more | 91% | 87% | 91% |
| White ground found | 79% | 50% | 57% |
| Expected area over seen area | 0.91 | 0.83 | 0.98 |
| The same, mornings with 2,000 km² or more | 0.87 | 0.71 | 0.67 |
| Area off by, mean of all mornings | 89 km² | 182 km² | 367 km² |

The largest storms, in km²:

| Morning | Seen | Version 2 | Version 1 |
|---|---|---|---|
| 13 August 2026 | 12,170 | 10,330 | 9,410 |
| 6 June 2026 | 9,770 | 8,380 | 5,990 |
| 14 June 2025 | 9,600 | 8,610 | 5,710 |

Of the ten mornings with 2,000 km² or more, version 2 came closer on eight. It was farther off on 21 June 2025 (2,240 against 2,280, seen 2,500) and 18 August 2026 (1,930 against 2,080, seen 2,790).

## Trying to break it

`scripts/map/second_attack.py`, asked after the test, decides nothing. `Simple` is a rival made up afterwards: the live model's chance for the circle, shared out by the last clear look alone, with no weather and no ground.

| | Squares | Less error than version 1 | Less error than `simple` |
|---|---|---|---|
| All | 7.3 million | 46% [36, 54] | 25% [19, 29] |
| White at the last clear look | 0.2 million | 69% [59, 75] | 5% [-9, 22] |
| Not white at the last clear look | 7.1 million | 27% [21, 33] | 29% [21, 34] |
| Last clear look the day before | 6.0 million | 57% [50, 62] | 6% [-4, 16] |
| Last clear look two days old or more | 1.3 million | 21% [7, 32] | 39% [30, 47] |
| Last clear look four days old or more | 0.5 million | 23% [10, 35] | 42% [32, 56] |
| Without the best three weeks | 6.7 million | 42% [30, 50] | 22% [15, 28] |

## Limits

- **Where the satellites saw the ground the day before, nearly all of the gain is the picture itself.** There the weather and the ground add little that can be told from chance. They matter when cloud has hidden the ground for two days or more.
- Big storms are still too small, at 87% of what was seen. Snow that falls in the last night is the hardest: on 20 August 2025 the map expected 70 km² and 200 were seen.
- The gain was 19% and 22% when 2023 and 2024 were left out in turn, and 46% here. Here the model had learned from both of those winters. We have not shown that this is the reason, so the next winter may bring less than 46%.
- Chances in the middle are too low: squares given about 45% were white 59% of the time.
- VIIRS pixels teach from two full winters and part of a third, which hold few big storms.
- The circle's chance, and so every score between the sites, is unchanged.

## The daily map

The workflow `map.yml` makes its maps with version 2 and keeps each day's pixels on the branch `map`. A trial map for 1 January 2027 was made by hand. The scored live run is not touched.
