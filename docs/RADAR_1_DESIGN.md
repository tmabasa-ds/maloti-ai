# Radar 1: can Sentinel-1 see Maloti snow under cloud, and is it worth building?

Written and committed on 29 December 2026 before any radar brightness was compared with snow. Jack agreed to the test that day. Free data only, winters 2018, 2019 and 2021 to 2024. 2020 has no NOAA forecasts and gives only radar background. 2025 and 2026 are not read.

## What was already known when this was written

Only pass times had been looked at, for 2022 to 2024. All passes come at about 18:40 local time; the archive has no dawn passes here. After Sentinel-1B failed in December 2021 a site is passed about 14 times in the 153 days, and 11% of the site-days with snow probably hidden under cloud had a pass that day (331 of 2,928). 18 of 28 hidden snow spells had no more than 4 such site-days.

## Data

- **Radar:** Digital Earth Africa's terrain-corrected Sentinel-1, open on AWS, no login. Cells of about 80 m in a 6 km box at each of the 97 sites, VV and VH in decibels. Each cell is compared with its own median over the other winters, same orbit.
- **Snow, from optical satellites:** the daily snow reading already in use (`snow_reading.csv.gz`: snowy, bare, or no clear view), where each winter was read by a reader that never saw it. Sentinel-2 as second judge, with the usual 5% of the site and 70% clear.

Known weaknesses: the optical reading is not ground truth. Frozen soil also darkens radar and comes with the same cold fronts as snow; wet soil brightens it. Dry snow is nearly invisible to this radar.

## Gate 1: does radar see snow under cloud?

Site-passes with no clear view that day, where the last clear reading (1 or 2 days before) and the next (1 or 2 days after) agree. Both snowy means snow lay there; both bare means bare. A small tree model (the project's usual settings) sees **radar only**: no height, date, place or weather. Each winter is scored by a model taught on the other five, with all site-passes whose readings either side agree, cloudy or clear.

**Pass:** at the cut-off that wrongly calls 5% of bare site-passes snowy, it catches at least 50% of the snowy ones. Reported beside it: the same on clear days, the published fixed rule (a drop of 2 dB or more), height alone, each winter alone, and the share of snow that **arrived** under the cloud (bare before, snowy after) that it catches.

## Gate 2: does it improve the daily snow map?

Every site-day D with no clear view and a clear reading on D+1, which is the answer. Two maps guess it with the same trees, each winter held out:

- **without radar:** the last clear reading and its age, near and similar-height sites up to D, NOAA's forecast weather for D and the three days before, height, slope, aspect, season;
- **with radar:** the same plus the latest pass of the last 3 days: its age, its Gate 1 reading and its raw changes.

**Pass:** on site-days with a pass that day, radar removes error with a 95% range above zero (winters and days redrawn, as in the hostile review).

## Gate 3: does it improve the forecast?

The published model's chances with each winter held out (`alike`). A small second model corrects them on the other winters, once with only the chance, the age of the last clear look and the last look, and once with the latest radar pass added (known by the evening two days before the target morning, the same cut-off as the optical images). This is a cheap stand-in for retraining.

**Pass:** on Sentinel-2, over all mornings, radar removes at least 2% of the error and the 95% range is above zero.

## What the answer will be

- Gate 1 missed: radar does not do the job here. Stop, and report 2 and 3 only as a check that nothing was missed.
- Gate 1 and 2 passed, 3 missed: worth adding to the snow map, not to the forecast.
- All passed: worth building.

One look at each gate. Any later variation is reported as an afterthought and cannot turn a miss into a pass.
