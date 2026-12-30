# How many days ahead can we call snow? Rules before scores

Written and committed on 30 December 2026, before any score beyond one day ahead was worked out. Jack asked for a test of two to five days ahead that shows how accuracy holds up.

**This is not a blind test.** The winters 2021 to 2024 have been scored many times, and 2025 and 2026 were opened by the blind test on 29 December. What is new is the lead. Nothing is tuned to any lead, and the whole test is run once.

## The question
At 00 UTC on a given day, what is the chance that snow will lie at a site on the morning one, two, three, four or five days later?

- **Forecast**: NOAA's run of that hour (GEFSv12, five members), out to hour 30, 54, 78, 102 or 126.
- **Satellites**: the newest image is from the day before the run, so for five days ahead it is at least six days older than the morning in question.
- The days in between come from the same run. Nothing later than the run is used.

## Models
Those of the blind test (`docs/BLIND_TEST.md`), same inputs and settings, taught once for each lead on 2000 to 2019. The snow reader learned from Sentinel-2 up to 2020. Each lead is then scored on the six winters 2021 to 2026.

| Rival | What it knows |
|---|---|
| `usual` | height, slope, aspect and time of year: what is usual there on that date |
| `noaa_terrain_wide` | NOAA's same run, taught the terrain |
| `satellite_wide` | the same satellite images, no forecast |
| `ecmwf_terrain` | ECMWF's main forecast of the same hour, taught the terrain, learning from nine other winters, later ones too, which favours it |

## Judges
Sentinel-2 and our own snow record, as in the blind test. Every lead is scored on exactly the same mornings, from 5 May (the first that a five-day outlook covers) to 30 September.

## New snow, the harder question
Snow that already lies tends to stay, so a five-day chance can look good without foreseeing anything. So the same scores are given for mornings at sites that were **bare at the last clear look even the five-day outlook had**. Snow there must have come since. These are the same mornings at every lead.

## When may we say "we can call snow N days ahead"?
At that lead and every shorter one:
1. the error (Brier score) is clearly lower than `usual`, `noaa_terrain_wide` and `satellite_wide` at the same lead, on both judges (95% range from redrawing whole weeks lies above zero), and
2. on Sentinel-2, a chance of 50% or more is right at least 70% of the time and catches at least half of the snowy mornings.

The same rule is applied to new snow on its own, and both answers are reported. ECMWF does not decide, but is reported at every lead, and if it is ahead of us at any lead that is said.

## Check before the scores count
The one-day chances, made by this new code from newly fetched forecasts, must agree with the published result of round 7 (`data/practice/round7.json`), which used the same teaching winters, on 2021 to 2024.
