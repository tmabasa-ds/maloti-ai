# The snow map's second step, version 2: rules before scores

Written and committed on 1 January 2027, before version 2 was worked out for any morning of 2025 or 2026.

**Why.** The first map makes the biggest storms too small (`docs/SNOW_MAP_RESULTS.md`): on 14 June 2025 it expected 5,710 km² of snow and Sentinel-2 saw 9,600. Its second step, which shares a circle's snow out over the 500 m squares, knows the ground and the weather forecast but not how much the satellites have already seen white.

**This is not a blind test.** The winters 2025 and 2026 are used, and the fault above was seen in them. Nothing in version 2 was chosen or taught on them.

## What changes

Only the second step. The chance for a circle still comes from the live model, unchanged. The chance that a square is white, given that its circle is snowy, now also uses what the VIIRS satellites saw up to the afternoon before:

- at the last clear look: the square's snow index (red against shortwave infrared, 375 m pixels) and red brightness, how many days ago, and the share of the circle that the snow reader took as white;
- on the day before, clear or not: the snow index, the cloud, and the reader's two answers on snow.

A look is clear when the snow reader gives cloud a chance under 50%. A square with no clear look yet that winter keeps version 1.

**Taught** on Sentinel-2 squares in snowy circles from August 2022 to September 2024. The open archive holds no VIIRS pixels of 2021 or of early winter 2022. The model settings are again those of `protocol.json`.

**Chosen on 2023 and 2024**, each left out in turn (`data/map/second_check.json`). Three versions were tried: this one, one also taught on the days without pixels, and the average of the two. They were nearly level (squared error 0.0187, 0.0197 and 0.0187 over the two winters added up) and the simplest of the best was kept. Against version 1 it had 19% less error in 2023 and 22% less in 2024. The live model that gives the circle's chance was taught on these winters at the 97 sites, so both versions look a little better there than they are.

## The test

All clear cells at 1,800 m or more on every Sentinel-2 morning of 2025 and 2026, as for version 1. Error is the Brier score. Ranges come from redrawing whole weeks 2,000 times. Two rivals:

- `one`: the map as it is now;
- `picture`: the last clear look carried forward, as the share of squares that were white given that look and its age in the winters taught. It asks whether the forecast adds anything to the picture.

**Version 2 replaces version 1 only if all of these hold:**
1. it has less error than version 1, with the 95% range above zero, and in each of the two winters;
2. it has less error than `picture`, with the 95% range above zero;
3. its average chance is between 0.8 and 1.25 times what was seen;
4. on mornings with 2,000 km² of snow or more, its expected area, added up, is closer to what was seen than that of version 1, and over all mornings its area is off by no more than that of version 1.

It is scored once. If a rule fails, the map stays as it is and the result is written down all the same.
