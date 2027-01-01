# The snow map two and three days ahead: results

Rules and code committed before any score: `docs/SNOW_MAP_DAYS_DESIGN.md` (commit `d486614`), the taught models in `6157060`. Scored once on 1 January 2027: `data/map/days.json`.

**Both leads meet every rule, so the map page offers both.** Not a blind test: the winters 2025 and 2026 had been used before. Nothing was taught or chosen on them.

## Between the sites

3,158 places at least 6 km from any site, judged by Sentinel-2. 9,697 snowy place-mornings. One day is the live model, scored earlier (`docs/SNOW_MAP_RESULTS.md`).

| Ahead | Snowy mornings found | Right at 50% or more | Less error than NOAA with the terrain | Less error than satellites alone | Average chance over seen |
|---|---|---|---|---|---|
| One day | 86% | 91% | 70% [63, 77] | 19% [7, 33] | |
| Two days | 70% | 87% | 48% [29, 67] | 34% [15, 47] | 0.85 |
| Three days | 64% | 85% | 39% [24, 54] | 37% [15, 48] | 0.82 |

One day and the longer leads were taught on different winters (2000 to 2024 against 2014 to 2024), so the step from one day to two is not the lead alone.

## On the 500 m squares

| Ahead | White ground found | Right at 50% or more | Less error than the last clear picture | Area expected over seen | The same, mornings with 2,000 km² or more |
|---|---|---|---|---|---|
| One day | 79% | 91% | 53% [44, 59] | 0.91 | 0.87 |
| Two days | 67% | 88% | 50% [36, 57] | 0.85 | 0.77 |
| Three days | 59% | 87% | 46% [30, 53] | 0.84 | 0.75 |

The largest storms, in km²:

| Morning | Seen | One day | Two days | Three days |
|---|---|---|---|---|
| 13 August 2026 | 12,170 | 10,330 | 9,170 | 9,390 |
| 6 June 2026 | 9,770 | 8,380 | 5,700 | 4,800 |
| 14 June 2025 | 9,600 | 8,610 | 8,340 | 8,190 |

The storm of 13 August 2026 was not on the ground at the last clear look: carried forward, that look gives 1,160 km² at two days and 720 at three.

## Trying to break it

`scripts/map/days_attack.py`, asked after the test, decides nothing. Less error than NOAA with the terrain:

| | Two days | Three days |
|---|---|---|
| 2025 | 67% [53, 73] | 55% [45, 61] |
| 2026 | 25% [9, 57] | 19% [8, 41] |
| Satellites alone expect snow | 79% [71, 84] | 71% [64, 76] |
| **Satellites alone expect bare ground** | **4% [-11, 24]** | **5% [-3, 15]** |
| Without the best three weeks | 34% [18, 58] | 28% [14, 47] |

## Limits

- **For snow that has yet to fall, there is no proven lead over NOAA with the terrain.** Where the satellites alone expect bare ground, we found 41% of the snowy mornings at two days and NOAA 52%; we were right more often (82% against 75%). The lead comes from knowing what already lies on the ground, and how long it stays.
- 2025 went far better than 2026, as at one day.
- Against satellites alone, the lead in 2026 by itself is not clear of zero at either lead.
- Big storms come out too small, more so than at one day. On 6 June 2026 three days ahead the map expected half of the area seen.
- The chances are too low on average, by 15% and 18% between the sites.
- On the squares the rival `one`, one number for every square, is weak: it never reaches 50%. The last clear picture is the fairer rival.
- ECMWF is not compared at these places.

## The daily map

From 30 April 2027 the workflow `map.yml` also makes the maps two and three days ahead, after the one-day map is saved, so they can never hold it up. It keeps hours 36 to 78 of each of NOAA's runs on the branch `map` (`later/`), because the models use the earlier forecasts of the winter too. Replaying 10 August 2026 with the daily code, with no image after that day, gave the scored chances at 300 places to eight decimals. The scored live run is not touched.
