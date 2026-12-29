# GenCast 2: GenCast itself, and more winters of WeatherNext 2

29 December 2026. Written and committed before any of these files was opened. Jack got access to Google's archive (free, CC BY 4.0) and asked for GenCast. 2025 and 2026 are not read. It follows `docs/GENCAST_1_DESIGN.md`; only what differs is here.

## The rivals

| Forecast | Winters | Run | Steps |
|---|---|---|---|
| GenCast, 50 members (`gencast_00`) | 2021 to 2024 | 00 UTC the day before, as ours | 12, 24, 36 hours |
| GenCast, 50 members (`gencast_06`) | 2021 to 2024 | 06 UTC the day before, six hours newer than ours | 12, 24 hours |
| WeatherNext 2, 32 members | 2022 to 2024 | 00 UTC the day before | 6 to 30 hours, every 6 |

GenCast has a value only every 12 hours. Its rain is spread evenly over each 12 hours and its temperature is drawn in a straight line between the hours it has. **The forecasts that teach it (ERA5, ECMWF) are thinned to the same 12 hours in the same way first**, so that it is not judged by a model that expects detail it lacks. With `gencast_00` only the first half of the last window is used. `gencast_06` has no temperature before 18 UTC, so its first value is held back to the start.

Taught the ways that worked in GenCast 1, always without the winter scored: by ERA5 (`era5_taught`, 2000 to 2019, 2021, 2022), and by ECMWF's main forecast (`ecmwf_taught`), each member scored and the chances averaged. New, now that there are other winters to learn from: `own_winters`, taught by the rival's own ensemble in its other winters together with ECMWF's ensemble. Both forms for snow on the ground, the two-step method for snowfall.

## Were the winters unseen by Google's model?

- GenCast: Google writes that each year came from a model fine-tuned only up to the start of that year (arXiv 2506.10772), about data it used for 2022 and 2023. Weights it published are marked "<2022". So **2022 to 2024 decide, and 2021 is reported on its own**.
- WeatherNext 2: weights marked "<2025" exist, so 2023 and 2024 may have been learned. That can only favour the rival. A lead over it stands; a lead for it would not.

## What counts

- Ours unchanged: `alike` and `version2`, chances saved before today.
- Sentinel-2 leads, then our own record; Landsat reported. Brier error against the rival version that does best on that judge.
- Ranges: `review.compare` changed to draw winters, then whole **weeks** within them.
- **We beat GenCast here** may be said, for snow on the ground or for snowfall separately, only if the range against the best GenCast version is above zero on both Sentinel-2 and our own record over 2022 to 2024. It is always said with the winters, that ours sees satellite images, and that these winters had judged us before.
- The same rule for WeatherNext 2 over 2022 to 2024, with 2022 already known.
- Also reported: each winter alone, the lead without our best week, and Google's forecasts against ECMWF's and NOAA's with terrain, none with satellites.

## The lead from GenCast 1

Whether WeatherNext 2 should replace or join NOAA inside our model is a separate question. It needs its own rules and is not tested here.

## Changes, made before any GenCast file was opened

- Google's GenCast folders for 2021 to 2023 were found to hold only the 00 and 12 UTC runs. `gencast_06` is dropped for every winter unless all four turn out to have it.
- WeatherNext 2 for 2022 stays the WeatherBench 2 copy used in GenCast 1. Google's own copy is a different draw of the same kind of forecast (ensemble averages correlate 0.9985 in temperature and 0.947 in rain on four days compared).
