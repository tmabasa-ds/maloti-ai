# GenCast 1: results

29 December 2026. Rules, committed before any download: `docs/GENCAST_1_DESIGN.md`. Numbers: `data/practice/gencast1.json`. 2025 and 2026 were not read. Nothing was spent and the live site is unchanged.

**We could not score GenCast itself. Its open forecasts cover only 2020, when almost no snow fell here. We scored its successor, WeatherNext 2, in winter 2022. For snow on the ground our model has 49% less error (range 34 to 62%). For snowfall there is no clear winner.** It is one winter that was used before, so it is a comparison, not proof.

**Later the same day:** two more winters were scored (`docs/WEATHERNEXT_RESULTS.md`). The lead on snow on the ground holds at 51%. The finding below, that Google's forecast is the best one here, does **not** hold in 2023 and 2024.

## Our error against the best version of WeatherNext 2

| | Judge | Less error than WeatherNext 2 with terrain | Without our best week |
|---|---|---|---|
| Snow on the ground | Sentinel-2 (564 snowy site-mornings, 39 days) | **49%** [34, 62] | 47% |
| | Our own record (1,106, 87 days) | **55%** [37, 69] | 52% |
| | Landsat (66, 10 days) | 43% [-22, 75], not clear | 24% |
| Snowfall | Sentinel-2 (117 snowfalls, 12 days) | 7% [-10, 26], not clear | -2% |
| | Our own record (211, 25 days) | 5% [-4, 20], not clear | 0% |

Ranges draw whole weeks. For snow on the ground ours is clearly ahead of all six versions of the rival on the first two judges. The best rival was picked after seeing all, which favours it.

## What must be said with the 49%

- **It is not GenCast.** Google reports WeatherNext 2 better than GenCast on 99.9% of its measures (arXiv 2506.10772), but snowfall is not among them. That suggests we would also lead GenCast, and does not show it.
- **It comes largely from satellite images.** Our model sees the latest ones and theirs does not. It is not a better weather forecast. Google does not make this product.
- One winter, used many times to judge us. It was also the winter Google tuned that model on, which favours it.
- 32 of the 64 members were used.

## The finding that matters more: theirs is the best weather forecast we have tried for snow on the ground

Without satellite images on either side, on Sentinel-2 in 2022, WeatherNext 2 with terrain had:

- 19% [9, 29] less error than NOAA with terrain (14% [4, 25] on our own record);
- 31% [22, 38] less than ECMWF's main forecast with terrain, and 34% [25, 41] less than its ensemble (30% and 32% on our own record).

Part of that is the teaching: the best version learned from 21 winters of ERA5, and ECMWF's from 7 at most. Taught by the same seven ECMWF winters it still had 20% less error than ECMWF's main forecast (0.1086 against 0.1358; worked out afterwards, no range). On Landsat, with only 10 snowy days, it was worse than NOAA. For snowfall it was level with both.

These comparisons were planned as background, in one winter. They are a lead to follow, not a result to quote.

## What would settle it

- **More winters of WeatherNext 2.** Google's own archive holds 2022 to now, free to read, CC BY 4.0, but only for a Google account that has asked for access. That would add 2023 and 2024.
- **GenCast itself, 2021 to 2024.** Google's help page says its archive runs from 2020 to July 2026, but another page says it was withdrawn from Earth Engine and BigQuery on 29 July 2026. Only someone with access can see whether it is still there.
- With those winters, the question worth asking is whether our model gets better when it reads WeatherNext 2 in place of NOAA.

## What may be claimed

- Yes: "In winter 2022, for whether snow would be lying at a mountain site the next morning, Maloti AI made about half the error of Google DeepMind's WeatherNext 2, even after that forecast was taught the terrain. Much of the gain comes from satellite images."
- No: "we beat GenCast", "we beat Google at forecasting weather, snowfall or storms", or the 49% without its winter.
