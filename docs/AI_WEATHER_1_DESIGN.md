# AI weather models 1: do they beat NOAA here?

Written and committed before any of these forecasts was compared with snow. Jack asked for the test on 29 December 2026 and added ECMWF as a rival the same morning. Nothing is rented or fine-tuned. The test winters, 2025 and 2026, are not read, the live site does not change, and nothing is locked.

Before writing this, only two things were looked at: which archives hold which days and fields, and the size of the numbers in them (units, holes).

## The forecasts

| Name | What it is | Winters | Learned from |
|---|---|---|---|
| `graphcast_gfs` | Google DeepMind's GraphCast, an open AI model, started from NOAA's analysis (NOAA/CIRA archive) | 2022 to 2024 | 1979 to 2021 |
| `graphcast_ifs` | the same model started from ECMWF's analysis | 2022 to 2024 | same |
| `aifs` | ECMWF's own AI model, the version of 2024 (0.2.1) | 2024 | 1979 to 2020 |
| `gfs` | NOAA's main physics forecast, same start as `graphcast_gfs` | 2022 to 2024 | |
| `gefs` | NOAA's ensemble, five members, the one our models use | 2000 to 2019, 2021 to 2024 | |
| `ifs` | ECMWF's main physics forecast | 2016 to 2019, 2021 to 2024 | |
| `ens` | ECMWF's ensemble, five members to match `gefs` | 2018, 2019, 2021 to 2024 | |

So no AI model learned from a winter it is scored on. Pangu-Weather, FourCastNet and Aurora are left out: their archives hold no precipitation. GenCast (2020) and NeuralGCM (2020) are left out because NOAA's ensemble has no 2020 winter here. FGN is left out because its weights are not open and 2022 was used while it was built. WeatherBench 2's runs of GraphCast started from ERA5 are left out because ERA5 uses observations made after the start time.

## Making it fair

Every forecast is the 00 UTC run of the day before, hours 0 to 30, on the same 0.25 degree cells. Snow is worked out the same way for all of them: precipitation in each 6 hours, times the share falling as snow from the temperature at the site's real height (6.5 K per km; all snow at 0 C or colder, none at 3 C or warmer, a straight line between). Moisture is not used, because ECMWF's stores and GraphCast hold none near the ground. None of the models gives snowfall in these archives except by such a rule.

Each model has its own smoothed ground, and moving temperatures from the wrong one would be unfair. The ground is chosen from the weather alone, with no snow data: of the grounds of GEFS, GFS and ECMWF, the one that leaves the least cell-to-cell scatter in the season's mean temperature once moved to sea level.

A day missing from one forecast is left out for all in that comparison.

## The snow

As in `docs/SNOWFALL_1_DESIGN.md`: a **snowfall** is bare ground read as snow at the next clear look, at most 7 days later, up by 10 points or more. The record is the round 7 reading. **Snow cover** is the round 7 reading on a clear morning.

2021 to 2024 has already been used to judge our own models. It has not been used to look at any of these forecasts except `gefs`, and nothing here is tuned on it, but it is not a blind test.

## The scores

Every forecast becomes a chance through the same one-input logistic curve on log(1 + mm of snow), trained on snowfall windows as in Snowfall 1. A curve is always fitted on other winters than the one it is scored on, and each forecast gets the same winters. Score: Brier error over windows. "Clear" means that both 95% intervals, resampling whole winters and calendar weeks, exclude zero.

**Question 1, the main one. Does an open AI model beat NOAA?** Winters 2022 to 2024, each held out in turn.
- 1a: `graphcast_gfs` against `gfs`. Same start, one forecast each, so this is AI against physics.
- 1b: `graphcast_gfs` against `gefs`, the forecast our models use now.
- **Yes** only if both are clearly better. **No** if both are clearly worse. Anything else is **not shown**, and each part is reported.

**Question 2. Does ECMWF beat NOAA?** `ifs` against `gefs` on 2016 to 2019 and 2021 to 2024, and `ens` against `gefs` on 2018, 2019 and 2021 to 2024, each winter held out in turn.

**Question 3. Do our own models beat ECMWF?** On 2021 to 2024. Ours are the published exam forecasts of Snowfall 1 (`blend_days`) and round 7 (`alike`), trained on 2000 to 2019. ECMWF's curves are fitted on 2016 to 2019 (`ifs`) and 2018 to 2019 (`ens`), so nobody has seen the exam winters. For snow cover the curve has two inputs: log snow in the run, and log of a simple snowpack carried from day to day from the same forecasts (4 mm melt per degree-day). Our snow cover model also sees satellite looks and ECMWF's forecast does not, so that comparison shows what the whole system adds, not a better weather model. "Yes" needs a clear win over both `ifs` and `ens`.

**Reported whatever they show, no verdict:**
- `aifs` in 2024, held out by calendar month, beside every other forecast on the same windows. One winter cannot settle anything.
- `graphcast_ifs`; and `graphcast_gfs` against `ifs` and `ens`.
- Whether AI adds to NOAA: a curve on `gefs` and `graphcast_gfs` together, against `gefs` alone.
- Snow cover for question 1, and the same scores with Sentinel-2 as judge.
- Ranking alone (area under the ROC curve), which no calibration can change.
- The wet-bulb rule of the project instead of temperature, where moisture exists (`gefs`, `gfs`, `graphcast_gfs`, `aifs`).
- Results by winter.

## What this can't show

Three winters are few. A single forecast is at a disadvantage against the mean of five. The record sees snow that lay until the next clear look, so it can't time a storm to the hour or measure depth. And a model that loses here could still be better after being taught these mountains, which is the larger idea and is not tested.
