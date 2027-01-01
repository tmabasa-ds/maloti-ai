# Snow at any place in the range: results

**Since 1 January 2027 the map uses version 2 of the second step** (`docs/SNOW_MAP_2_RESULTS.md`), which has 46% less error on the 500 m squares than the one below. The scores between the sites are unchanged.

Rules, committed before any score: `docs/SNOW_MAP_DESIGN.md` (commit `980e37f`). Scores: `data/map/between_sites.json` and `data/map/fine.json`, each worked out once on 31 December 2026.

**The model holds between the sites, and the finer step is used.** Not a blind test: the winters 2025 and 2026 had been opened before. The ground is new, and nothing was taught again.

## Between the sites

3,158 places at least 6 km from every site and 1,800 m or higher, 176,372 clear mornings on Sentinel-2, 9,697 of them snowy on 60 days.

| | Error the model removes | 95% range | 2025 | 2026 | Right at 50% or more | Snowy mornings found |
|---|---|---|---|---|---|---|
| Our model | | | | | 91% | 86% |
| NOAA with the terrain | 70% | 63 to 77% | 75% | 65% | 83% | 36% |
| ECMWF with the terrain | 67% | 60 to 73% | 70% | 64% | 70% | 54% |
| Satellites alone | 19% | 7 to 33% | 16% | 21% | 89% | 85% |

Average chance 5.5%, snow seen on 5.5%. All three rules are met.

| Mean height | Places | Snow seen | Average chance | Error removed, NOAA | ECMWF | Satellites |
|---|---|---|---|---|---|---|
| under 1,400 m | 1,086 | 1.7% | 0.2% | 4% | 6% | -45% |
| 1,400 to 1,800 m | 3,369 | 0.1% | 0.2% | 36% | 33% | 62% |
| 1,800 to 2,200 m | 1,956 | 1.5% | 1.4% | 60% | 56% | 28% |
| 2,200 to 2,500 m | 1,149 | 7.3% | 7.3% | 69% | 64% | 14% |
| 2,500 to 2,800 m | 891 | 17.9% | 18.4% | 77% | 71% | 18% |
| over 2,800 m | 538 | 30.9% | 31.5% | 78% | 76% | 12% |

Under 1,400 m the chance does not match what Sentinel-2 calls snow, so by the rule that ground is not mapped. We did not look into why. The map stops at 1,800 m, where the second step was taught.

## Down to 500 m

Taught on 802,677 cells in snowy circles, 2021 to 2024 (42% of them white). Scored on 7.3 million clear cells on 134 days of 2025 and 2026, 307,125 of them white.

- 31% less error than one number for all cells (28 to 35%), and 29% less than a number for each 100 m of height (25 to 33%).
- Average chance 3.5%, seen 4.2%: 0.83 of what was seen, inside the rule's 0.8 to 1.25 but on the low side.
- At 50% or more a cell was white 87% of the time. That finds 50% of the white cells.

## Trying to break it

`scripts/map/attack.py`, asked after the test, decides nothing. New ground only, error removed:

| | NOAA with the terrain | ECMWF with the terrain | Satellites alone |
|---|---|---|---|
| Bare at the last clear look (2,997 snowy mornings) | 48% [26, 63] | 62% [43, 81] | 25% [5, 53] |
| Last clear look two days old or more | 46% [28, 60] | 37% [20, 52] | 25% [5, 50] |
| Without the best three weeks | 69% [64, 73] | 70% [63, 75] | 25% [10, 43] |
| 10 km or more from every site | 65% [50, 77] | 64% [53, 75] | 22% [8, 41] |

## Limits

- **Most of the lead over the agencies comes from the satellite image of the day before.** Their forecasts do not see one here. Against a model that sees only the images, the lead is 19%, and its low end is 7%.
- "Bare at the last clear look" is not the same as nothing seen: the reader also gets glimpses of snow through broken cloud.
- The biggest storms come out too small. On 14 June 2025 the map expected 5,710 km² of snow and Sentinel-2 saw 9,600. The second step does not know how much of the circle the satellite has already seen white. That is the next thing to improve.
- Places near each other share the same storm, so the number of mornings overstates the evidence. The ranges redraw whole weeks for that reason.
- ECMWF had only its 00 UTC run here, as did NOAA. One day ahead only.
- Sentinel-2 marks bright cloud as snow now and then, and the other way round.

## Checks

- At the 97 sites the new code gives the same chances as the code of the live run (largest difference zero, on 9 and 15 May 2025).
- Summaries of a VIIRS pass agree exactly with those of `scripts/data/viirs_raw.py`.
- Sentinel-2 read in whole tiles gives the same answer as the record at the sites on 98.8% of 5,918 shared mornings.

## The daily map

`.github/workflows/map.yml` makes tomorrow's map from May to September, after the live run has fetched the forecasts. It reads the branch `live` and writes the branch `map`. The scored run of 2027 is not touched, and the map is not part of its test.
