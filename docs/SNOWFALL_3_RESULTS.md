# Snowfall 3: results

30 December 2026. Rules and choice: [SNOWFALL_3_DESIGN.md](SNOWFALL_3_DESIGN.md), committed before the scores below. Code: `src/maloti/snowfall3.py`,
`scripts/data/snowfall3_run.py`. Numbers: `data/practice/snowfall3_check.json`, `snowfall3_building.json`, `snowfall3_attack.json`.

## In short
On the winters 2025 and 2026, which taught it nothing, version 3 makes **26 to 30% less error than ECMWF's forecasts on Sentinel-2's snowfalls and 21 to 22% less on
our own record**, all clear of chance. It makes 22% and 14% less than version 2, also clear. When it says 50% or more, snow fell nine times in ten, and it catches
81% of the snowfalls Sentinel-2 saw.

Two things it does not show:
- **It does not beat ECMWF's forecast given the same method.** There it is a tie (-3% on both judges). The gain is in what we do with a forecast, not in the
  mix of forecasts.
- **It narrowly misses our own mark for "strong against today's forecasts".** That asked for a clear lead over ECMWF main, ECMWF's ensemble and NOAA on both
  judges. Five of the six are clear. NOAA on Sentinel-2 is +33% with a range from -0.1% to +54%.

This was not a blind test. Version 2's result on these two winters was known when version 3 was designed. The next fresh evidence is the winter of 2027.

## The check, 2025 and 2026
Error removed by version 3, with 95% ranges from redrawing whole weeks. Every rival is moved to the real height of each site, fitted to past snow, and given
the same "did it last" step.

| Against | Sentinel-2, 356 snowfalls | Own record, 484 snowfalls |
|---|---|---|
| ECMWF main forecast | **30%** [10, 45] | **22%** [2, 37] |
| ECMWF ensemble (5 members) | **26%** [12, 39] | **21%** [4, 34] |
| NOAA ensemble | 33% [-0.1, 54] | **14%** [7, 21] |
| Our version 2 | **22%** [11, 31] | **14%** [4, 22] |
| ECMWF main, version 2's method | 28% [-7, 47] | **22%** [4, 37] |
| ECMWF ensemble, version 2's method | 25% [-10, 43] | **23%** [5, 38] |
| ECMWF main, version 3's method | 1% [-31, 24] | -1% [-12, 9] |
| ECMWF ensemble, version 3's method | -2% [-29, 18] | -2% [-13, 8] |
| Both ECMWF, version 3's method | -3% [-32, 16] | -3% [-12, 6] |

It expected 0.96 and 0.85 of the snowfalls seen (0.8 to 1.25 allowed). Landsat saw only 25 snowfalls and cannot decide. There version 3 expected more than twice
what was seen, and leads every rival, mostly within chance.

## With 2021 to 2024 added
Six winters, each scored by models that did not learn from it, 923 and 1,131 snowfalls. The older four helped choose version 3, so they flatter it.

| Against | Sentinel-2 | Own record |
|---|---|---|
| ECMWF main | 22% [13, 30] | 20% [11, 28] |
| ECMWF ensemble | 21% [13, 29] | 22% [13, 30] |
| NOAA | 14% [3, 28] | 12% [7, 16] |
| Version 2 | 10% [4, 15] | 9% [5, 13] |
| Both ECMWF, version 3's method | 8% [-2, 16] | 0% [-6, 7] |

On older winters alone the gain over version 2 is 5 to 6%. The 14 to 22% of 2025 and 2026 is probably on the lucky side.

## What made the difference
- **The air above.** Temperature, moisture, freezing level and wet-bulb temperature at three heights, and wind pushed up the slopes. This is the largest gain, above
  all for ECMWF's forecast. Given the air of ten days earlier, the model's error more than doubles, so it does use the day's own air.
- **A say for every place.** About 2% on older winters, 2% here.
- **Smaller**: a better "did it last" step, calmer trees, odds averaged in place of chances.

What did not help is in the table of the design document: storm types, a pure physical calculation, the run of a day earlier, more satellite looks, ECMWF's
ensemble as a third part, and averaging many models.

## Trying to break it
- Without our best week the lead over both ECMWF forecasts is 22 to 24% on Sentinel-2 (clear) and 14% on our own record (one of two clear). Without our best three
  weeks it is 12 to 17% and 5 to 6%, mostly within chance. A good part of the lead comes from a few storms.
- 2025 and 2026 each show a lead over every forecast as issued, on both judges.
- When it says 80 to 100%, snow fell 99% of the time. Between 40 and 80% it is a little too careful.
- Version 2 and its rivals come out exactly as the blind test published them. The script stops if they do not.

## A fault in the first try
The check was first run with the wrong ground height for ECMWF's forecasts, for our model and its rivals alike. It showed because version 2 did not match the blind
test's published number. The height was corrected to the one the models were taught with, nothing else was changed, and the check was run again. The first
run's numbers are kept in `data/practice/snowfall3_check_wrong_ground.json`: 31 to 33% and 19 to 22% over ECMWF, and NOAA on Sentinel-2 just clear. The corrected run
is the one that counts, and it is the less kind of the two on that point.
