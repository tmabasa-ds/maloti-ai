# A tougher ECMWF rival: results

Rules, committed before any of these rivals was fitted: `docs/ECMWF_RIVAL_DESIGN.md`. Numbers: `data/practice/ecmwf_rival.json`. 2025 and 2026 were not read. These scores come after the exam winters, 2021 to 2024, had been read many times. They are a critique, not a new test.

**Snow on the ground: the win survives. Our model has 55% less error than ECMWF's forecast taught the terrain (range 36 to 66%, Sentinel-2). Snowfall: the win does not survive. The gap shrinks from about 20% to about 8% and is no longer clear.**

The old ECMWF rival was weak in part. Its temperature was at the site's real height, but it knew nothing of slope, aspect or season and learned one simple curve. The new rivals have the terrain and the same learning as our models, and no satellite images.

## Our error against the best ECMWF rival on each judge

| | Judge | Less error than ECMWF with terrain | Winters better |
|---|---|---|---|
| Snow on the ground | Sentinel-2 (1,454 snowy site-mornings, 106 days) | **55%** [36, 66] | 4 of 4 |
| | Our own record (2,409, 259 days) | **60%** [39, 70] | 4 of 4 |
| | Landsat (138, 25 days) | 35% [-17, 64], not clear | 3 of 4 |
| Snowfall | Sentinel-2 (567 snowfalls, 34 days) | 7% [-12, 24], not clear | 4 of 4 |
| | Our own record (647, 71 days) | 8% [-4, 22], not clear | 3 of 4 |

The best rival was picked after seeing all six, which favours ECMWF. On snow on the ground ours is clearly better than all six on Sentinel-2 and on our own record.

For snowfall, ours was ahead of all six on both judges, but the range is above zero only against the weakest one. The ranges here are also stricter than in `docs/AI_WEATHER_1_RESULTS.md`: they draw winters and then days within them.

## What must be said with the 55%

- **Most of it comes from the satellite images.** Our model sees the latest ones and ECMWF's forecast does not. It shows what the whole system adds for these mountains, not a better weather forecast. ECMWF does not make this product.
- It is about whether snow is lying on the ground the next morning, at 97 sites, over four winters that had been used before.
- Without satellites on either side, NOAA with terrain had 16% [7, 27] less error than the best ECMWF with terrain on Sentinel-2, and 16% [3, 25] on our own record. This is **not** proof that NOAA forecasts better here: its version learned from 20 winters and has wind and moisture, and ECMWF's learned from at most 7 and has neither.
- The ensemble is 5 of ECMWF's 50 members, and the main forecast of 2023 is on a coarser grid.

## Snowfall with the same winters

With both taught on 2016 to 2019 only and by the same recipe, our snowfall model on NOAA's forecast had 11% [-4, 26] less error than ECMWF's on Sentinel-2 and 8% [-3, 19] on our own record. Not clear either.

## What may be claimed

- Yes: "For whether snow will be lying at a mountain site tomorrow, Maloti AI makes about half the error of ECMWF's forecast, even after that forecast is taught the terrain. Most of the gain comes from combining it with satellite images."
- No: "we beat ECMWF at forecasting snowfall", "we forecast weather better than ECMWF", or the earlier 18 to 22% and 69 to 70%.
