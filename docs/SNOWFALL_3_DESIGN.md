# Snowfall 3: a stronger model, rules before scores

Written and committed on 29 December 2026, after version 2's result on 2025 and 2026 was known (4 to 11% ahead of ECMWF given our method, not proven) and
before any version 3 idea was scored.

## The two questions, kept apart
1. **How good is the forecast?** Against what a person can get today: NOAA's and ECMWF's forecasts, as issued and moved to the real height of each site.
2. **Is it our method or our mix of forecasts?** Against ECMWF's forecast given exactly our method, new improvements included. This is the hard rival. A lead on
   question 1 is never written up as an answer to question 2.

## Winters
- **Building:** 2000 to 2024 (not 2020), each winter scored by models that did not learn from it. All of it is used data; many ideas will be tried, so its scores flatter.
- **The check:** 2025 and 2026, opened by the blind test the same evening. No idea here may be tuned, chosen or dropped on them. The finished model is scored on
  them **once**, after the choice is committed. This is not a blind test: I have seen how version 2 did there. It is the first look for anything new.
- Fresh evidence can only come from May 2027.

## Ideas, in order
- A. Better use of what NOAA already sends: timing within the day, the coldest and wettest members, temperature while it falls, several rain-snow lines.
- B. New from NOAA's archive: temperature, moisture, height and wind at 700 and 500 hPa, and the run issued a day earlier (ten members in place of five).
- C. Learners that suit few storms: more stable trees, chances that may not fall when forecast snow rises, averages over seeds.
- D. A better "did it last" step: sun, height, slope, night cold.
- E. More looks to learn from: Sentinel-2 and Landsat windows, longer windows, ground that was already partly white.
- F. Several weather models joined: NOAA, ECMWF's main forecast and its ensemble.

Added at 23:35 the same evening, on Jack's suggestion, before any of them was scored:
- G. Vertical profiles: temperature, humidity and the freezing level at several heights, not only 700 and 500 hPa.
- H. Orographic lifting: wind direction and speed against the slope and shape of the mountains, times the moisture carried.
- I. Wet-bulb temperature at the site and through the layer above it, to part rain, sleet and snow.
- J. Storm types: cold front, cut-off low, and other, from the 500 hPa height, wind and temperature. Rules from textbooks or groups found without
  looking at snow.
- K. Physics built into the learner: the snow a physical calculation gives as the starting point, with only corrections learned, and directions that cannot
  be reversed (more cold snow never lowers the chance).

An idea stays only if it lowers the error on the building winters **in most winters**, not only in total. The number tried is reported.

## The check, 2025 and 2026
Judges: Sentinel-2 windows (up to 10 days) and our own record (up to 7). Error is the Brier score, ranges from redrawing whole weeks as in the blind test
(`blind.versus`) and also winters pooled with 2021 to 2024.
- **Strong against today's forecasts** if, on both judges, the error is clearly lower than ECMWF's main forecast, ECMWF's ensemble and NOAA's, each at the site's
  real height with a fitted curve and the same "did it last" step.
- **Better than version 2** if the error is lower on both judges; clear if the range is above zero.
- **Beats ECMWF given our method** only if clear against the best of the ECMWF versions on both judges.
- The level: expected over seen snowfalls between 0.8 and 1.25.

Whatever comes out is reported, and a miss is a miss.

## The choice, written before the check
Made on the building winters alone, late on 29 December 2026. 2025 and 2026 had been scored by nothing new when this was committed.

**Version 3** is two parts whose daily chances are averaged as odds:
- `noaa3`: NOAA's forecast with version 1's inputs, plus the air above (`snowfall3.AIR`).
- `ecmwf3`: ECMWF's main forecast with version 2's plain inputs, plus the air above, taught on NOAA's 24 winters and ECMWF's eight together.

Both parts give each place its own say in both steps, use calmer trees (at least 200 site-days in a leaf), and let height, slope, aspect and season bear on
whether snow lasted.

About 40 variants were scored on the building winters. The change in error against what each was added to, own record / Sentinel-2, and winters better of 24 / 6:

| Idea | Change | Winters better | Kept |
|---|---|---|---|
| A. Timing, members, wet bulb near the ground | -1.5% / +2.1% | 16 / 2 | no |
| B. Run issued a day earlier | -0.2% / -0.1% | 16 / 3 | no |
| C. Calmer trees | -0.3% / -0.5% | 18 / 5 | yes |
| C. Many models on redrawn storms (7) | +0.7% / -0.7% | 13 / 4 | no |
| D. Height, slope, aspect and season in "did it last" | -0.9% / -1.1% | 16 / 4 | yes |
| E. More looks to learn from (three ways) | -0.4 to -0.9% / -0.1 to +0.2% | up to 17 / | no |
| New: each place its own say | -2.3% / -2.1% | 20 / 5 | yes |
| New: each place its own answer to wind | +0.2% / -0.9% | 10 / 3 | no |
| G and H together, NOAA (two models averaged) | -1.4% / -1.8% | 16 / 4 | yes, in one model |
| G and H together, ECMWF | -6.3% / -2.7% | 6 of 8 / 4 | yes |
| H alone, NOAA | 0% / -0.9% | 12 / 3 | with G |
| I. Wet bulb in the free air alone | +0.3% / +1.0% | 13 / 2 | with G only |
| J. Storm types and the day's pressure pattern | +1.0% / +1.4% | 12 / 2 | no |
| K. Physics with learned constants, averaged in | +0.8% / -1.1% | 9 / 2 | no |
| F. ECMWF's ensemble as a third part | -0.3% / +1.9% | mixed | no |
| Averaging odds in place of chances | -0.5% / -0.6% | 7 of 8 / 5 | yes |
| Weights learned for the parts | +2.5% / -0.3% | 3 of 8 / 3 | no |

"New" ideas were not on the list above. They came from looking at where the error on the building winters lies: about 60% of it is which places get snow within a
storm, not whether there is a storm.

An estimate from one to five members says 31 of NOAA's members in place of five would take off about 1% more. Not done.

The rivals of the check are named in `scripts/data/snowfall3_run.py` (`RIVALS_NOW`, `RIVALS_V2`, `RIVALS_V3`), and `claims` works out the answers.
