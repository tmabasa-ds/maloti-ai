# The blind test: winters 2025 and 2026

Written and committed before any satellite image of these winters was opened by this project. On 29 December 2026 Jack gave the go-ahead to freeze the model and the pass mark and run the test once. This follows `docs/PROTOCOL_2_PROPOSAL.md`, which was a draft until now. Where the two differ, this file counts.

**The question.** For the mornings of 1 May to 30 September 2025 and 2026, at 97 mountain sites, does our model give a better chance of snow lying on the ground, one day ahead, than (1) NOAA's forecast taught the terrain and (2) the satellites alone?

## What is frozen

- **The models**: `models/blind/model.pkl.xz`, fingerprint in `models/blind/model.json`. Fitted once on 2000 to 2024 (2020 has no NOAA forecasts, so it teaches only the snow reader). The test reads this file and fits nothing.
- **Ours**: `alike` (`src/maloti/round7.py`), unchanged since it passed the exam in `docs/ROUND_7_RESULTS.md`.
- **The snow reader**: turns what Terra and Aqua measured into cloud, bare or snow. Taught by Sentinel-2 from 2017 to 2024. No image of 2025 or 2026 teaches anything.
- **The code**: `src/maloti/blind.py` and `scripts/blind/run.py`. They were rehearsed on 2023 and 2024 with models that had learned nothing after 2022, and gave exactly the same chances as the research code (`scripts/data/round7_run.py`), site by site and day by day.

## The rivals that decide

- `noaa_terrain_wide`: NOAA's forecast at the site's real height, with height, slope, aspect and season, in the same trees, with no satellite input.
- `satellite_wide`: every satellite input our model sees, and no forecast.

## The judges that decide

- **Our own snow record**: the reader's view of the morning itself, from Terra and Aqua. The model never sees that day's images. The reader is the same one that feeds the model, so this judge cannot carry a pass alone.
- **Sentinel-2**: snow on at least 5% of the clear ground within 3 km, with at least 70% of it clear.

## Pass mark

Error is the Brier score. For each rival on each judge, take the rival's error minus ours, with a 95% range from drawing whole weeks, all sites together, across the two winters (2,000 draws, seed in `protocol/protocol.json`).

- **Passed**: all four ranges lie above zero.
- **Failed**: any of the four lies wholly below zero.
- **Not shown**: anything else.
- **Cannot decide**: either judge has fewer than 100 snowy site-mornings or fewer than 10 snowy days. This can only make a pass harder. It is the rule already set for 2027.

The two winters are opened together, once. If the answer is "not shown" or "cannot decide", it stays that. No winter is added, because Terra and Aqua have ended. The live winter of 2027 is a separate test with its own rules (`docs/LIVE_2027_DESIGN.md`).

## Also reported, never part of the verdict

- NOAA's forecast as it comes, and our model without terrain.
- Landsat 8 and 9 as a third judge, which sees too few snowy mornings to decide.
- Each winter on its own.
- **ECMWF**: its main forecast and five members of its ensemble, 00 UTC like NOAA's, taught the terrain. These models were frozen on 29 December 2026 in `models/live/`. A lead here comes mostly from satellite images that ECMWF's forecast does not use.
- **Snowfall**: version 2 against four ECMWF versions, also from `models/live/`, on pairs of clear looks (`docs/SNOWFALL_2_DESIGN.md`). A clear answer is not expected.

## Where the data come from

| Input | Source |
|---|---|
| NOAA GEFSv12, 00 UTC, control and four members | NOAA's open archive |
| ECMWF main forecast and ensemble, 00 UTC | ECMWF open data |
| Terra and Aqua snow maps (MOD10A1, MYD10A1, version 6.1) | NASA's own archive (NSIDC) |
| Sentinel-2 | Open archive on AWS |
| Landsat 8 and 9 | Microsoft Planetary Computer |

**One source differs from the development winters.** Those came from Microsoft's copy of the NASA maps. That copy has nothing from 26 June to 31 August 2025, which was found by listing file names. So both test winters are read from NASA's original files. The reader for them must first reproduce our record of winter 2024, or the test does not start. It does: of about 14,700 site-days each for Terra and Aqua, 10 differ slightly, all on 11 May and 25 June 2024, which NASA reissued after our copy was made. A pixel by pixel comparison confirmed that.

## What exists, checked by file name only

- NOAA and ECMWF: all 153 runs of both winters, no file missing.
- Terra: NASA lists every day but 12 May 2025, 13 and 15 June 2026. Aqua: every day but 3 July 2025, 30 May and 5 July 2026.
- Sentinel-2: 668 scenes in 2025 and 652 in 2026, against 533 in 2024, because a third satellite was flying.
- Landsat: 55 days in 2025 and 58 in 2026.

## Missing data

- Nothing is filled in. A morning without a Terra map gets no chance from any model and is not scored, as in every earlier winter. A day without Aqua is one look fewer.
- A satellite file that cannot be read after six tries is left out by name. More than two in a month for one satellite, or more than 1% of a winter's Sentinel-2 or Landsat scenes, stops the run before anything is scored.
- Terra or Aqua with fewer than 145 days in a winter stops the run before anything is scored.
- If a fault stops the run before any score exists, the fault is mended, written down here and the run started again. Once a score exists, nothing is run again.

## Afterwards

The result goes on the website and into `docs/BLIND_TEST_RESULTS.md`, whatever it is. The model is not adjusted to these winters and tested on them again.
