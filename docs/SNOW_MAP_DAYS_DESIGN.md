# The snow map two and three days ahead: rules before scores

Written and committed on 1 January 2027, before any chance two or three days ahead was worked out away from the 97 sites.

**This is not a blind test.** The winters 2025 and 2026 are used, and the longer leads were scored on them at the 97 sites on 30 December (`docs/LEAD_TIMES_RESULTS.md`), with older satellites and another set of winters taught. Nothing here is taught, tuned or chosen on them.

## What a lead means

For the morning of day D, a lead of L days uses NOAA's run of 00 UTC on day D-L and satellite images up to the afternoon of that same day. The days in between come from the run. This is how the live run works at one day.

## Circles

The live model's inputs and settings, taught again for each lead at the 97 sites. Taught on 2014 to 2019 and 2021 to 2024: the later hours of NOAA's runs have to be fetched anew, and older winters were left out to save time, before any score. The snow reader is that of the live run, unchanged. A place hears the 97 sites only, as on the one-day map.

Rivals, taught on the same mornings at the same lead: `noaa`, NOAA's same run with the terrain; `satellite`, the same images with no forecast.

ECMWF is not compared here. At the 97 sites our lead over ECMWF with the terrain was 40% at two days and 41% at three (`docs/LEAD_TIMES_RESULTS.md`).

## Squares

The second step of the one-day map (`docs/SNOW_MAP_2_DESIGN.md`), same inputs and settings, taught again for each lead on Sentinel-2 squares of 2022 to 2024. What the satellites last saw is `L` days old or more. A square without a clear look yet uses the ground and the weather only.

Rivals: `picture`, the last clear look carried forward, as the share of squares that were white given that look and its age at that lead in the winters taught; and `one`, the circle's chance times one number for every square.

## The test

2025 and 2026 together, judged by Sentinel-2, each lead once. A lead passes only if all of these hold:

1. at places 6 km or more from every site and 1,800 m or higher, less error (Brier score) than `noaa` and `satellite`, with the 95% ranges from redrawing whole weeks above zero;
2. there, a chance of 50% or more is right at least 70% of the time and finds at least half of the snowy mornings;
3. there, the average chance is between 0.8 and 1.25 times what was seen;
4. on the squares, less error than `picture` and `one`, with the 95% ranges above zero;
5. on the squares, the average chance is between 0.8 and 1.25 times what was seen, and squares given 50% or more are white at least 70% of the time.

**Two days goes on the site only if it passes. Three days only if both pass.** Otherwise the map stays at one day and the result is written down all the same. Mornings that were bare at the last clear look are reported on their own, and decide nothing.
