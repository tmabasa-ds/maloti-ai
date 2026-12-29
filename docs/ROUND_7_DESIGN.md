# Round 7: a fresh exam

Written and committed before the exam images were downloaded and before any round 7 model was fitted. Jack approved the fresh exam on 29 December 2026. The test winters, 2025 and 2026, are not read and nothing is locked.

## Why a fresh exam

The round 6 model met three of four conditions and missed the fourth by 0.02 percentage points (`docs/ROUND_6_RESULTS.md`). Its judge, Landsat 2000 to 2019, had been used three times. Trying again on it would prove nothing. Landsat images from 2021 to 2024 have not been read by anyone on this project.

The earlier results stay as they are: the round 5 and 6 models did not meet every condition on the 2000 to 2019 images, and passing here would not change that.

## What makes it fair

Until now each winter was held out in turn, so a model scored on 2022 had learned from 2021, 2023 and 2024. That is not good enough for an exam on those winters. In round 7, **nothing from 2021 to 2024 teaches or chooses anything**:

- **Snow reader:** taught by Sentinel-2 from 2017 to 2020 only. 2017 and 2020 are added because 2018 and 2019 alone hold too little snow. 2020 has no NOAA forecasts, so it teaches the reader and nothing else.
- **Forecast models:** trained on 2000 to 2019 only. This applies to the published model too, which is retrained the same way so that both sit the same exam.
- **Choice between versions:** made on our own snow record for 2000 to 2019, each winter held out in turn and read by a reader that did not see it.
- **Landsat teaches nothing**, in any winter.

This is also the harder and more useful question: a model that only knows the past, asked about later winters.

What cannot be undone: the list of inputs was designed in rounds 3 to 6 with 2021 to 2024 among the development winters, scored on MODIS and Sentinel-2. So this is a fresh judge, not a blind test. Only 2025 and 2026 can be that.

## The exam images

`scripts/data/landsat_c2.py` reads Landsat 7, 8 and 9 from Collection 2 on Microsoft Planetary Computer, because the Collection 1 archive used before ends in 2021. Sites, 500 m cells, snow rule, 5% and 70% are unchanged. Collection 2 gives surface reflectance and different quality bits, so the two archives are first compared on 2018 and 2019, satellite against satellite, with no model involved. If they agree on snow or no snow on fewer than 98% of shared clear site-mornings, the exam is not held until that is understood.

Added on 29 December, before any result from an exam image was seen: the 2022 download failed for two reasons. The archive refused some requests and the reader kept repeating the refusal, which is fixed. And 4 of the 762 files for that winter are damaged in the archive: they do not start like an image file, and gave the same answer each time. A scene with such a file is left out by name. If more than 1% of the other scenes cannot be read after five tries, the download stops.

## What is tried

All versions are the round 6 model `daily_wide` with inputs added. Every input is known when the forecast is made.

1. `wide`: round 6 unchanged.
2. `weather`: plus the forecast weather of each of the last three days on its own (snowfall, mean temperature, melt, humidity, wind, freezing height at the site), so that a cold snap and a thaw are not averaged together.
3. `alike`: plus the latest clear readings at sites of similar height, weighted by distance (60 km) and by height difference (150 m), and the same for the amount. Snow lies above a line, and sites at the same height tell where that line is.
4. `weather_alike`: both.

The lowest Brier error on our own record for 2000 to 2019 wins.

## The conditions, unchanged

Against the published model, on **Landsat 2021 to 2024** and on **Sentinel-2 2021 to 2024**:

1. it removes error, with a 95% interval from resampling whole winters above zero;
2. its average chance is closer to how often snow was seen.

All four must be met. The winner sits the exam once and nothing is changed afterwards. If it misses one, the published model stays and that is reported. With four winters the interval is rough, and that is reported too.

Also reported, whatever they show: the scores against NOAA's own forecast, satellites alone and the same model without terrain, all trained on 2000 to 2019 with the same trees.
