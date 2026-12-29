# Does NASA's cloud fault hurt snow forecasts in other mountain ranges?

Written and committed before any satellite image or forecast from the three ranges was read. Jack approved the test on 29 December 2026. The Maloti test winters, 2025 and 2026, are not read, the live model is not touched, and nothing from 2025 or later is read for any range.

## The question

In the Maloti, NASA's daily snow map marks most heavy snow as cloud. This asks two things of three ranges nobody here has looked at:

1. **Is the fault there too?**
2. **Does it cost a forecast its accuracy?**

## The ranges

| Range | Box (N, S, W, E) | Sites | Height of sites |
|---|---|---|---|
| High Atlas, Morocco | 33.0, 30.5, -9.0, -4.0 | 100 | 2,271 to 3,425 m |
| Central Zagros, Iran | 33.8, 31.0, 49.0, 52.0 | 100 | 2,600 to 3,658 m |
| Great Basin, Nevada and Utah | 41.0, 37.5, -117.5, -114.0 | 100, plus snow stations | 2,342 to 3,233 m |

They were picked for being dry, mostly treeless and on three continents. The sites are the 100 highest points of a 0.1 degree lattice in each box, by the mean height of the 3 km around them. Snow was not looked at. A New Zealand box was counted and dropped before any image was read: it needs a second forecast download and is very cloudy.

Winters run from November to March and carry the year they start in. 2002 to 2018 and 2020 to 2023 are scored: 21 winters. 2019 has no forecasts from a single model version; it only teaches the snow reader.

## The test

One forecast, made for the next day, as in the Maloti: NOAA GEFSv12 run at 00 UTC the day before, newest usable satellite image two days old. Same places, weather, inputs and trees every time. Only the daily snow record that teaches and feeds it changes:

- **map**: what NASA's maps report, Terra first, Aqua where Terra is blank. Snow is NDSI 0.1 or more on at least 5% of the ground, with at least 70% of the ground reported.
- **full**: the round 4 snow reader, taught again in each range by Sentinel-2, using what MODIS measured under its own cloud mask.
- **blanked**: the same reader, kept only on mornings when NASA's maps reported something.

`full` and `blanked` differ in one thing: the mornings NASA blanked. That comparison is the test. `full` against `map` is what repairing the map is worth in practice, and also contains the reader's better snow calls.

Winters are held out in seven groups of three. The reader never saw the winter it reads, nor the winters being scored.

## The judges

- **Landsat** 5, 7, 8 and 9, Collection 2. It teaches nothing.
- **Sentinel-2**, winters 2018 and 2020 to 2023. It teaches the reader, always from other winters.

Both: at least 70% of the ground seen, snow on at least 5% of it. "Error" is the Brier error. Ranges are 95% intervals from resampling whole winters.

## What counts as yes or no, for each range

**The fault is there** if, on both judges, NASA's maps report heavy-snow mornings (more than half the ground) less than half as often as bare ones, with the whole 95% interval below one half. It is **not there** if either interval lies wholly above one half. Otherwise unclear.

**It hurts the forecast**, from the error `full` removes from `blanked`:

- **Yes**: the 95% interval is above zero on both judges.
- **No**: on both judges the interval's top is below 5%.
- **Not proven**: anything else, including yes on one judge only.

**It travels** if at least two of the three ranges say yes to both questions. One look. Nothing about the test changes after the scores are seen.

In the Great Basin, snow stations (SNOTEL) measure the water in the snow every day under any sky. If the two satellites disagree there, the stations decide: yes if `full` removes error from `blanked` on all station mornings with the interval above zero, where snow means at least 0.5 inch of water. They are reported either way.

## What the pilot showed

The same code was first run on Maloti development winters 2003 to 2024, all scored many times before, without the Landsat exam images (`data/cloudfault/maloti_pilot.json`). It is a check of the method and not evidence for the new ranges.

| Maloti pilot | Landsat, 17 winters | Sentinel-2, 6 winters |
|---|---|---|
| Heavy-snow mornings NASA reported | 4% of 186 | 13% of 582 |
| Bare mornings NASA reported | 97% | 98% |
| Error `full` removes from `blanked` | -7% [-19, 6] | 13% [11, 15] |
| Error `full` removes from `map` | 5% [-16, 23] | 17% [13, 21] |

**By this rule the Maloti would be "not proven".** Landsat drops snowy mornings with a cloud mask of its own (round 5), so it mostly sees the mornings NASA also reports, and that favours a forecast taught on those mornings. On Landsat `full` was better on snowy mornings and worse on bare ones. The rule is kept strict all the same.

Because of that, one more number is reported and **does not change any verdict**: ranking (area under the ROC curve), which does not move when a judge drops snowy mornings at random. In the pilot `full` ranks better on both judges (Landsat 0.9946 against 0.9935, difference [0.0003, 0.0025]).

## Known limits

- Sentinel-2's cloud mask also takes some snow for cloud, and it is not fully independent of the reader.
- The reader is taught by five or six winters since 2017 in each range.
- Trees in the Great Basin hide snow from every satellite here. A station is one point in a 3 km circle.
- Where snow lies all winter, a missing look matters less, so a range can have the fault and not be hurt by it.

## Changes made after the data was fetched and before any score

- Three Landsat scenes over the Atlas (6 and 8 November 2022) are refused by the archive every time, 3 of 225 that winter. They are left out by name. The download was set to stop above 1% unreadable; that limit is now 2%. No other scene limit was reached.
- NOAA lacks one file for each of two forecast runs (24 November 2004, 13 January 2006). The mornings they forecast are not scored.

## The first scoring is void, and why (29 December 2026, written before the second)

The test was scored once and read "no" in all three ranges (`data/cloudfault/first_run/`). The snow reader had found only 17% to 38% of the snowy mornings Landsat and Sentinel-2 saw, against 74% to 87% in NASA's own maps, so it could not have put back what NASA blanked. The cause is a fault in the download, not in the test:

- The Sentinel-2 class layer was read shrunk, which uses small preview copies stored in each file. This archive makes them by averaging class numbers, so a pixel between snow (class 11) and bare ground (class 5) reads as cloud (class 8). Snowy ground was thrown out as cloud and the reader learned to do the same.
- Shown on four scenes read both ways (`scripts/data/cloud_fault_check.py`): shrunk, 12% to 27% of the ground reads as cloud or its shadow; at full size, 0% to 9%.
- The Maloti results are not affected. They used another archive, read the same way, and it gives the full-size answer on these scenes.

Sentinel-2 is read again at full size and the test is scored again with the same ranges, sites, winters, model, judges and yes and no rules. MODIS, Landsat, stations and forecasts are unchanged. Two things are weaker than a clean first look: the Landsat scores of the first run have been seen, and this is the second scoring. Both runs are published.

One check is taken over from round 4, which had it from the start: the reader must agree with Sentinel-2, on winters it did not see, better than NASA's map does. Where it does not, the second question is **not testable** in that range, whatever the scores say.
