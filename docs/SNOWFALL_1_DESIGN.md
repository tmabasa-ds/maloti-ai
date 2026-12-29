# Snowfall 1: the chance that snow falls

Written and committed before any snowfall model was fitted or scored. Jack asked for a first version on 29 December 2026. The test winters, 2025 and 2026, are not read. Nothing is locked, the live site does not change, and this does not alter the snow-cover model or protocol 1.2.1.

Before writing this, only two things were looked at: how often the snow record for 2000 to 2019 shows ground turning white, by length of gap, and how many snow reports the public weather stations hold. No forecast was compared with either.

## What counts as a snowfall

No instrument in the study area records snowfall for us yet, so the first version uses **fresh snow seen from space**.

- The record is the round 7 snow reading (Terra and Aqua, reader taught by Sentinel-2 from 2017 to 2020 only).
- A **window** runs from one clear look at a site to the next. Only windows of 1 to 7 days count, and only those that open on bare ground (read as no snow, under 5% covered).
- A window holds a **snowfall** if the ground is read as snow at the closing look and the covered share has risen by at least 10 percentage points. Otherwise it holds none. The snow-cover rule is 5%; 10 is used here because one-day changes near 5% are often flicker in the reading.

So "snowfall" here means *snow that fell and was still lying at the next clear look*. Snow that melted before the clouds parted is counted as none, and snow falling on snow is not judged.

## What is forecast

A chance for each site and each day D: fresh snow between the satellite pass on D-1 and the pass on D. It uses the NOAA GEFS run issued at 00 UTC on D-1 and earlier runs, and the shape of the ground. **It uses no satellite image**, so clouds cannot stop it on the day.

Clouds usually hide the day itself, so the record rarely says which day in a window it snowed. The chance for a window is one minus the product of (1 - chance) over its days. Models are trained to that by expectation-maximisation: a window without snowfall marks all its days as none; a window with one shares it among its days in proportion to the current daily chances; the model is refitted; five rounds.

## What is tried

- `linear`: a logistic model on the forecast worked out at the site's real height, the season, slope and aspect.
- `trees`: boosted trees on the same inputs, settings from the protocol.
- `blend`: the average of those two daily chances.
- `blend_days`: `blend`, plus the forecast weather of each of the three days before D.

The lowest Brier error over windows in 2000 to 2019, each winter held out in turn, wins. That choice is committed before the exam.

## Rivals, trained the same way on the same windows

- `season`: time of year and height only. What you would say with no forecast.
- `noaa`: NOAA's own forecast snowfall at the height of its own ground (amount and share of members), calibrated.
- `no_terrain`: the chosen model with the forecast at the height of NOAA's ground and no slope or aspect.
- `height_only`: snowfall worked out at the site's real height, calibrated, nothing else. Shows whether the learning adds anything to a simple height correction.

## What counts as success

The chosen model is trained on 2000 to 2019 and sits one exam on 2021 to 2024. Nothing is changed afterwards. It succeeds only if all of these are met:

1. **It beats `noaa`** on Brier error over windows of our own record.
2. **It beats `season`** on the same windows.
3. **It beats `noaa` on Sentinel-2**: windows between two clear Sentinel-2 looks up to 10 days apart, same bare start and 10-point rise. Sentinel-2 from 2021 to 2024 teaches nothing here.
4. **It beats `noaa` at places it never saw**: five groups of sites, each scored by a model that saw no site within 15 km of the group, on our own record.
5. **The level is right**: the number of snowfalls it expects on our own record is between 0.8 and 1.25 times the number seen.

"Beats" means two 95% intervals of the error removed both lie above zero: one from resampling whole winters, one from resampling calendar weeks. Four winters are few, so one interval alone is not enough.

Reported whatever they show, and not part of the verdict: the gain over `no_terrain` and `height_only`; results by winter and by window length; how often snow came at each stated chance; windows opening on partly covered ground (5 to 50%), for ranking only; and the 5-point rule instead of 10.

## What can and cannot be checked without station records or Professor Grab's dates

A look at NOAA's public archive of station reports found no usable mountain record: Mokhotlong (2,200 m) has 41 reports in the winters 2000 to 2005 and none of snow; Qacha's Nek has 15. Three lower stations with people reporting the weather (Bethlehem 1,695 m, Barkly East 1,819 m, Shaleburn 1,614 m) reported snow on a few dozen days.

**Station check, one-sided.** On each UTC day with snow reported at one of the three (present weather 68 to 79 or 83 to 86, manual or automatic 70 to 78 or 85 to 87; May to September, 2000 to 2019 and 2021 to 2024), take the average chance over study sites within 60 km that lie above the station, for the forecast covering that day. Report how often that is among the highest 5% of days for those sites, and the same for `noaa`. Every chance comes from a model that did not see that winter. If snow fell on the lower ground it very likely fell above, but a day without a report means nothing, so false alarms cannot be checked this way. This is evidence, not a condition.

**Cannot be checked now:** snow that fell and melted unseen, so the true snowfall frequency; the exact day or hour; depth or water content; snow falling on snow. The mountain station records and the dated list behind the 161 snowfalls of 2003 to 2016 would settle the first two.
