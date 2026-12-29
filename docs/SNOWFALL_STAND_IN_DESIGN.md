# Snowfall against ECMWF's reconstructed weather, 2000 to 2015: rules

Written on 29 December 2026, before any of these scores were seen. ECMWF's real forecasts for 2007 to 2015 sit on tape behind a queue of weeks. ERA5,
ECMWF's reconstruction of past weather, is free today for every winter from 2000. This test puts ERA5 where ECMWF's forecast goes in Snowfall 2.

## What it can and cannot show
- ERA5 comes from ECMWF's model (the 2016 version, about 31 km) **and the observations of the day itself**. It is not a forecast. A result here is
  supporting evidence and never "we beat ECMWF's forecast".
- The question is the one Snowfall 2 left open: does joining NOAA's forecast to ECMWF's weather, our way, beat ECMWF's weather used alone the same way?
  Both sides get the same ERA5, so its hindsight does not favour us.
- These winters are used. NOAA's forecast and the snow record of 2000 to 2015 have trained earlier models, though the choice of version 2 was made on
  2016 to 2019. 2025 and 2026 are not read; the ERA5 store used ends in January 2023.

## Data
ERA5 from WeatherBench 2, 0.25 degree, precipitation in each 6 hours and temperature every 6 hours, the same hours, cells, lapse rate and inputs as `ifs`,
with ERA5's own ground height. Winters 2000 to 2019, 2021 and 2022.

## Models, all from `maloti.snowfall2` unchanged
- Ours: the average of `full` (NOAA) and `taught` (ERA5 read by a model taught on NOAA and ERA5 winters). Same recipe as version 2, nothing re-tuned.
- Rivals, from ERA5 alone at reading time: `own` (taught on ERA5), `taught`, and `both` (the average of those two, so that averaging alone earns us nothing).
  The rival that counts is the one we gain least on.
- NOAA alone is reported.

## Scoring
Winters 2000 to 2015 in four groups of four (every fourth winter). Each group is scored by models taught on all the other winters. Own record, clear-look
windows, Brier error, ranges from redrawing winters and then days, as before. Sentinel-2 did not fly in these years, so there is no independent judge.

1. **Clear gain**: the 95% range of the gain over the best rival is above zero.
2. **Level right**: expected over seen snowfalls between 0.8 and 1.25.
3. **The stand-in is a hard enough rival**: on 2016 to 2019, 2021 and 2022, each winter left out in turn, the better of ERA5 `own` and `taught` has no more
   error than the better of the same two made from ECMWF's real forecast, with the same training winters and windows.

"Supports" needs all three. If 3 fails the test says nothing about ECMWF's forecast, whatever 1 says. If 1 fails, it does not support us, and that is reported.
