# AI weather models 1: results

Rules, committed before any of these forecasts was compared with snow: `docs/AI_WEATHER_1_DESIGN.md`. Numbers: `data/practice/ai_weather1.json`. The test winters, 2025 and 2026, were not read. The live site is unchanged and nothing is locked.

**An open AI weather model, used as it comes, was not shown to beat NOAA here. ECMWF did not beat NOAA on snowfall either. Our own models beat ECMWF as scored here, but the snowfall win did not survive a tougher rival.**

**Corrected the same day: do not quote section 3.** Against ECMWF taught the terrain (`docs/ECMWF_RIVAL_RESULTS.md`), our snowfall lead is 7 to 8% and not clear, and our snow on the ground lead is 55% [36, 66] on Sentinel-2, mostly from satellite images.

2021 to 2024 had already been used to judge our own models, so this is a fair comparison but not a blind test.

## 1. AI against NOAA: not shown

GraphCast (Google DeepMind, started from NOAA's analysis), winters 2022 to 2024, which it did not learn from. 23,313 windows, 494 snowfalls on 61 dates. Positive means less error.

| | Against NOAA's main forecast (GFS) | Against NOAA's ensemble (GEFS) |
|---|---|---|
| Our record (decides) | -4.4%, winters [-17.6, 8.0], weeks [-16.7, 6.3] | +1.4%, [-10.2, 16.0], [-9.4, 11.4] |
| Sentinel-2 | **-32.4%** [-45.7, -15.6], [-50.0, -16.8] | **-22.2%** [-30.8, -17.8], [-35.1, -13.3] |
| Snow cover | -1.4% [-3.7, -0.3], [-6.7, 3.1] | +2.5% [1.7, 4.1], [-1.3, 6.4] |
| Wet-bulb rule | -3.0% [-17.4, 10.2], [-15.6, 8.4] | +4.1% [-9.0, 19.0], [-8.4, 14.5] |

On our record it is a tie. On Sentinel-2, which was reported but does not decide, AI was clearly worse in all three winters. Much of that comes from a few storms, above all late May 2023, where NOAA's main forecast had far more snow and was right. Over the three winters GraphCast forecast 48% more snow at the sites than GFS and 54% more than GEFS.

- **Adding AI to NOAA** did not help: -0.7% [-9.8, 5.5], [-8.2, 6.4].
- **GraphCast started from ECMWF's analysis** against GEFS: +4.2% [-0.9, 17.3], [-4.7, 11.8]. Not clear.
- **ECMWF's AIFS, winter 2024 only** (111 snowfalls on 12 dates): 17% less error than GEFS and 9% less than GFS, 1% more than ECMWF's main forecast and 6% more than its ensemble. No interval from weeks excludes zero, and one winter settles nothing.

## 2. ECMWF against NOAA: a tie on snowfall, better on snow cover

| ECMWF against GEFS | Snowfall, our record | Snowfall, Sentinel-2 | Snow cover |
|---|---|---|---|
| Main forecast, 8 winters | -2.9% [-12.3, 5.9], [-12.5, 5.4] | -11.2% [-32.0, 0.8], [-27.1, 0.2] | **+11.5%** [2.8, 23.3], [3.8, 20.1] |
| Ensemble (5 members), 6 winters | -2.2% [-12.5, 6.3], [-13.1, 6.7] | -8.0% [-25.0, 3.1], [-20.6, 2.1] | +3.8% [0.4, 9.8], [-1.5, 9.2] |

Snow cover from ECMWF's main forecast is the one place a rival source clearly beat the forecast our models use now.

## 3. Our models against a simple ECMWF rival (superseded by `docs/ECMWF_RIVAL_RESULTS.md`)

Winters 2021 to 2024. Ours learned from 2000 to 2019 only.

| Less error than ECMWF's | Main forecast | Ensemble (5 members) |
|---|---|---|
| Snowfall, our record (31,963 windows, 647 snowfalls) | **19.6%** [11.7, 30.8], [9.9, 28.8] | **18.5%** [9.9, 32.7], [7.0, 29.2] |
| Snowfall, Sentinel-2 | **22.0%** [7.8, 36.7], [6.5, 35.8] | **18.1%** [7.7, 30.0], [4.4, 30.2] |
| Snow cover | **68.7%** [52.6, 75.2], [58.6, 76.1] | **70.3%** [53.1, 76.8], [60.0, 77.4] |

Better in 4 of 4 winters in every row.

**What must be said with it:**
- "ECMWF" here is its forecast turned into a chance by one simple curve, after moving it to each site's real height. It is not ECMWF's own snowfall product, and the ensemble is 5 of its 50 members.
- ECMWF's curves had only two to four earlier winters to learn from, and ours had 20. So ECMWF's level came out too low (413 and 405 snowfalls expected, 647 seen; ours 485). **Check added after seeing the scores:** with ECMWF's curves fitted on the exam winters themselves, which is more than fair to it, ours still has 15.1% [8.9, 25.0] and 14.0% [5.9, 26.4] less error, and 19.3% and 16.8% on Sentinel-2, all clear.
- **"Snowfall" here is fresh snow still lying at the next clear satellite look.** Against 131 storms reported by people (`docs/SNOWFALL_DATES_RESULTS.md`), our model showed no gain over NOAA. ECMWF has not been scored on those storms, so the win above must not be stated as "we forecast storms better than ECMWF".
- Our snowfall model still expects too few snowfalls, the condition it missed in Snowfall 1.
- The snow cover gap is mostly because ours sees the latest satellite look and ECMWF's forecast does not. It shows what the system adds, not a better weather model.

## What this means for a Maloti AI weather model

Once ECMWF's forecast is taught these mountains too, our snowfall lead over it is no longer clear. So learning the terrain matters, whichever global forecast is fed in. That does not prove that fine-tuning an AI weather model would work. That is still untested.

For any such model, the licence matters. GraphCast's weights are for non-commercial use only (CC BY-NC-SA 4.0). ECMWF's AIFS weights are CC BY 4.0.

The next step suggested here, ECMWF's forecast as an input beside NOAA's, was tried the same day and brought no gain: `docs/ECMWF_INPUT_1_RESULTS.md`.

## The data

- ECMWF: WeatherBench 2 (main forecast 2016 to 2022, ensemble 2018 to 2022) and ECMWF open data (2023, 0.4 degree; 2024). Four runs of 2023 are absent (30 April to 2 May, 12 July). Our own TIGGE download was not needed.
- WeatherBench 2 also has an ensemble store for 2016 to 2024. About one file in six is missing from it, so it was not used.
- GraphCast, GFS: NOAA archives on AWS, complete for the three winters. 40 GraphCast runs from late August 2024 on are missing from the archive's index and were read from the files.
- The ground each model's temperature belongs to was chosen from the weather alone (`ai_weather1_grounds.json`).
