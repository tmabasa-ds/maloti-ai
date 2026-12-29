# Does Google's WeatherNext 2 make our models better?

29 December 2026. Jack: "lets cook with what we have". Written and committed before any of these models was fitted, and before WeatherNext 2 was scored on 2023 or 2024. Its 2022 scores were known (`docs/GENCAST_1_RESULTS.md`), and gave the idea. 2025 and 2026 are not read. The live site and the live run are not changed.

WeatherNext 2 alone is scored against ours on 2022 to 2024 by the rules in `docs/GENCAST_2_DESIGN.md`, without waiting for GenCast.

## The candidate for snow on the ground

Our model `alike` learned from NOAA's forecasts of 2000 to 2019. WeatherNext 2 has only three winters, all of them scored here, so nothing learns from it. Instead:

- **`swap`**: `alike` with NOAA's forecast for the day taken out and the same quantities from another forecast put in, everything else (satellite looks, terrain, season, weather since the last look) kept. It learns from ERA5, the record Google's model learned from, in 2000 to 2019 only, and then reads each WeatherNext 2 member. The members' chances are averaged.
- **`google`, the candidate**: the plain average of `alike` and `swap`.

Shown but not candidates: `swap` alone, and `join` (`alike` with both forecasts in one model).

## The candidate for snowfall

- **`google`**: Snowfall 2's average of a NOAA part and an ECMWF part, with a third equal part: its two-step method taught by ERA5 of 2000 to 2019 and read from the WeatherNext 2 members.

## The control

An average of two models often beats one, whatever the second reads. So the same recipe is also read from **ECMWF's main forecast** (`ecmwf`). Only if `google` clearly beats `ecmwf` as well is the gain Google's.

## Verdict, each target on its own

On 2022 to 2024 together, ranges drawing winters and then weeks, `google` **helps** if all hold:

1. less error than our model with a range above zero on Sentinel-2 **and** on our own record;
2. better in at least two of the three winters on both;
3. expected snow between 0.8 and 1.25 times what was seen, or closer to 1 than our model, on both.

Anything else is "not shown". Landsat is reported.

## Limits known beforehand

- These winters have judged us many times, and 2022 gave the idea. A yes is a reason to run it live in 2027 beside the present model, not a new headline.
- Google's published operational weights are marked "<2025", so its 2023 and 2024 forecasts may come from a model that had seen those winters. That would flatter it. 2022 came from the copy in WeatherBench 2, made while that winter was used for tuning. So **even a yes needs a live check**.
- Three winters hold few storms. A small gain will not show.
