# Snowfall 2: did it fall, and did it last

Written and committed on 29 December 2026, before any April or October snow was looked at and before the new model was scored on 2021 to 2024. Jack asked for a snowfall forecast that beats ECMWF's. The winters 2025 and 2026 are not read, the live site does not change, and nothing is locked.

## Why a second version

The first version missed its own level check, was no better than NOAA on reported storms, and its lead over ECMWF's forecast taught the terrain was about 8% and not clear (`docs/ECMWF_RIVAL_RESULTS.md`, pull request 17). It learned one thing, "snow seen at the next clear look", which mixes two: snow that fell, and snow that was still there. A dusting that melts by noon counted as no snowfall.

## The new model

**Two steps, learned together.** For each day, the chance that snow falls. For snow that fell, the chance that it is still seen at the closing look, from the warmth forecast on the days between, the number of days, and how much was forecast to fall. The chance for a window is 1 minus the product, over its days, of (1 minus fell times lasted). Every forecast used was issued before the day it describes. The warmth of later days is only used to judge a window. The forecast of the day itself never sees it.

**Two weather models.** The published chance is the average of two parts, each an average of a logistic curve and boosted trees:
- `full`: NOAA's ensemble at the site's real height with wind and moisture, as in version 1, plus height and the region's mean and highest snow that day.
- `taught`: ECMWF's main forecast, read by a model that learned from NOAA's winters and ECMWF's together. The two forecasts share the same inputs (no wind or moisture), so ECMWF, with few winters, can borrow what 19 or more NOAA winters teach about these mountains.

ECMWF's forecast is open data (CC BY 4.0), so using it is allowed. **This changes what a win means: not "NOAA beats ECMWF", but "ECMWF's forecast, joined with NOAA's and taught these mountains, beats ECMWF's own".**

## How it was chosen

Only on winters up to 2019, each scored by models that had not seen it. Error (Brier, times 100,000) on the own record, 2016 to 2019, 37,942 windows with 325 snowfalls:

| | Error |
|---|---|
| Version 1, linear and trees | 438 |
| ECMWF taught the terrain, as in pull request 17 (main forecast) | 483 |
| ECMWF, same with the two steps | 410 |
| `taught` alone | 387 |
| `full` alone | 391 |
| **`full` and `taught`** | **353** |

On 2000 to 2019 with NOAA alone, the two steps lowered the error of the logistic curve from 828 to 712, in 19 of 20 winters, and to 684 once the amount of snow was added to the second step. About forty variants were tried, so these numbers are flattering.

## Exam A, the one that counts: April and October

No snowfall or snow cover model here has seen April or October in any year, as input or as answer. The model learns from May to September of every winter from 2000 to 2024 except 2020. The judge is Sentinel-2, read as in `scripts/data/sentinel2_check.py`, in April and October of 2017, 2018, 2019 and 2021 to 2024, on windows of at most 10 days that open and close in the same month. A snowfall is bare ground (under 5%) that rises by 10 points or more, as before.

Learning on June to August and scoring May and September of 2000 to 2019 raised the error by only about 3% against learning on all months, so the step to new months is reasonable, though the model then expected 15% too few.

**Rivals.** ECMWF's main forecast and its five-member ensemble, each with height, slope, aspect, season, the region's snow and the same two steps:
- learning from ECMWF's own winters (`ifs_own`, `ens_own`),
- learning from NOAA's winters too (`ifs_taught`, `ens_taught`). The first of these is also a part of our model, so it is the hardest rival.

**Conditions**, all needed to say version 2 beats ECMWF at snowfall:
1. Less error than the rival that does best, picked after seeing all four, with a 95% range above zero (`review.compare`: years, then days within them).
2. Expected snowfalls between 0.8 and 1.25 times those seen.
3. At least 100 snowfalls on at least 8 closing days. With fewer, the exam cannot decide.

Beating `ifs_own` and `ens_own` but not the taught ones is reported as exactly that: a win over ECMWF with its own archive, but not over ECMWF given our method.

## Exam B, used winters: 2021 to 2024, May to September

The model learns from 2000 to 2019 only. The rivals learn from every other winter, exam winters among them, which favours them. Judges: Sentinel-2 and the own record. These winters have been read many times. This exam can take a claim away. It cannot prove one.

## Exam C, dustings on reported dates

A dusting is often gone before any satellite passes, so people are the only judge. A second small model gives the chance that somebody somewhere in the region reports snow that day. Inputs: the region's mean and highest snow, cold precipitation, precipitation, lowest temperature, the day before, and the season. It is a logistic curve taught on the reported dates of May to September 2013 to 2024, once on NOAA and once on ECMWF, and averaged. On those winters, each held out, it was **no better than ECMWF read the same way** (Brier 0.0628 against 0.0643 and 0.0629). So no win is expected.

The fresh judge is every dated report of snow in the Maloti-Drakensberg in April and October of 2016 to 2019 and 2021 to 2024, from the same sources as `docs/SNOWFALL_DATES_DESIGN.md`, collected and committed before any chance for those months is compared with them. A win needs less error than both ECMWF versions with the range above zero.

## If it fails

It is reported as a miss, the marks stay, and nothing is tried again on the same months.

## Added after the dates were collected and before any chance was compared with them

The list is `data/events/snowfall_dates_edge.csv`. Every row counts for the whole region. October 2022 is left out of exam C, because the log for that year was last edited in August 2022 and no other full list covers that month. Left out as doubtful: 26 October 2017 (the source repeats the place list of 10 October word for word, and the log has a fall on the 28th), 14 April 2017 (Tarkastad, far from the study area), and paper dates of 3, 13 and 25 October whose year cannot be read. The pages were read through a tool that summarises them.

Three things settled while writing the code, before any score. ECMWF's ensemble starts in 2018 in the free archives, so each comparison uses every window that both sides have, and the best rival is the one our model gains least on. Three ECMWF runs (27 to 29 April 2023) are missing from the archive: windows touching those days are left out. And in exam A every model, ours and the rivals, learns from the same years.
