# WeatherNext 2, three winters: as a rival and inside our models

29 December 2026. Rules, committed first: `docs/GENCAST_2_DESIGN.md` (rival) and `docs/WEATHERNEXT_INPUT_DESIGN.md` (input). Numbers: `data/practice/gencast2.json`, `data/practice/weathernext_input.json`. Winters 2022 to 2024, used many times before. 2025 and 2026 were not read. GenCast itself is not scored: its files could not be fetched this time.

**We still lead WeatherNext 2 clearly for snow on the ground: 51% less error (range 37 to 65%). For snowfall there is still no clear winner. Putting WeatherNext 2 inside our models is not shown to help, so they stay as they are. The hint from 2022 that Google's forecast is better here than NOAA's did not hold up in 2023 and 2024.**

## 1. As a rival

Taught the terrain, no satellite images, best of six versions for snow on the ground and of three for snowfall.

| | Judge | Our error against its best version | Winters |
|---|---|---|---|
| Snow on the ground | Sentinel-2 (1,050 snowy site-mornings, 77 days) | **51%** less [37, 65] | 3 of 3 |
| | Our own record (1,804, 203 days) | **56%** less [41, 68] | 3 of 3 |
| | Landsat (95, 19 days) | 68% less [35, 92] | 3 of 3 |
| Snowfall | Sentinel-2 (388 snowfalls, 28 days) | 3% less [-22, 24], not clear | 2 of 3 |
| | Our own record (490, 58 days) | 4% less [-16, 20], not clear | 2 of 3 |

Much of the lead on the ground comes from satellite images, which ours sees and theirs does not. It is not a better weather forecast.

## 2. The 2022 lead that vanished

In 2022 WeatherNext 2 with terrain had 19% less error than NOAA with terrain on Sentinel-2. In 2023 it had 45% **more** and in 2024 73% **more**. Over the three winters it is 9% worse, range -90 to 20%, not clear, and the same on our own record (8% worse). It expected far too much snow in 2023 and 2024. Against ECMWF the picture is alike: ahead in 2022, behind in the two others. `docs/GENCAST_1_RESULTS.md` called this a lead to follow. It has been followed, and it does not hold.

## 3. Inside our models: not shown to help

| Added to ours | Judge | Less error than ours now | Same recipe with ECMWF instead | Google over ECMWF |
|---|---|---|---|---|
| Snow on the ground | Sentinel-2 | 4% [-4, 8] | 3% [-4, 6] | 1% [-5, 5] |
| | Our own record | **6%** [2, 10] | **5%** [2, 7] | 1% [-2, 4] |
| | Landsat | -15% [-99, 3] | -6% [-51, 8] | -8% [-35, 0] |
| Snowfall | Sentinel-2 | -1% [-15, 9] | -3% [-12, 1] | 2% [-7, 10] |
| | Our own record | 3% [-5, 8] | 0% [-5, 3] | 3% [-4, 8] |

- The rules asked for a clear gain on Sentinel-2 **and** our own record. Snow on the ground has it on our own record only, and snowfall on neither.
- ECMWF's forecast in the same place gives nearly the same gain. So what little there is comes from averaging two models, not from Google.
- Landsat leans against it.
- The other forms (Google's forecast in place of NOAA's with no average, or both in one model) change nothing in this.

## What it means

This is the fourth forecast source tried inside or beside our models (GraphCast, ECMWF twice, now WeatherNext 2) with the same answer: whose weather forecast is used matters little here. The gains so far came from satellite images, from terrain, and from separating "did it fall" from "did it last". The next gain is likelier from fresher or better looks at the snow and from more recorded storms.

## What may be claimed

- Yes: "In winters 2022 to 2024, for whether snow would be lying at a mountain site the next morning, Maloti AI made about half the error of Google DeepMind's WeatherNext 2, even after that forecast was taught the terrain. Much of the gain comes from satellite images."
- No: "we beat GenCast", "we beat Google at snowfall, storms or weather", "Google's forecast is better than NOAA's here", or that WeatherNext 2 improves our model.
