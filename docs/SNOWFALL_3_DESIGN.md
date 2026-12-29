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
