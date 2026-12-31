# Snow at any place in the range: rules before scores

Written and committed on 31 December 2026, before any chance away from the 97 sites was worked out or compared with snow. Jack asked for a stronger product. Until now the model spoke for 97 sites and said nothing about the ground between them.

**This is not a blind test.** The blind test opened the winters 2025 and 2026 on 29 December. What is new is the ground: thousands of places that no model, reader or choice of ours has ever used.

## Part 1: does the model hold between the sites?

**Places.** Every 0.025 degrees (about 2.6 km) from 28.4 to 30.9 S and 27.5 to 29.7 E: 8,989 places, `data/map/places.csv.gz`. Terrain is worked out as for the sites.

**Model.** The one frozen for the live winter of 2027 (`models/live/`), taught on 2000 to 2024 at the 97 sites. It is not taught again and nothing in it is changed. It does not know a site's name or position, only height, slope, aspect, weather and images, so it can be asked about any place. A place gets VIIRS measurements from its own 3 km circle (NOAA-20 and NOAA-21). Where the model listens to other sites, a place listens to the 97 sites only, never to another place, and never to a site within 5 km.

**Time.** For the morning of day D: NOAA's run of 00 UTC on D-1 and images up to the afternoon of D-1. The live run also has the 06 UTC run, so it knows a little more than this.

**Rivals**, from the same file, each asked at the same places: `noaa` (NOAA taught the terrain), `ecmwf` (ECMWF's main forecast, 00 UTC, taught the terrain), `satellite` (VIIRS alone).

**Judge.** Sentinel-2 over the whole range in 500 m cells, by the rule used all along: a cell is snowy at NDSI 0.4 and green 0.1, a place counts when 70% of its circle was seen, and it is snowy when 5% of the circle is.

**What decides.** *New ground*: places at least 6 km from every site, so that no circle shares ground with one the model learned from, with a mean height of 1,800 m or more. The model **holds between the sites** if on new ground, 2025 and 2026 together:
1. it has clearly less error (Brier score) than each of the three rivals: the 95% range from redrawing whole weeks lies above zero, and
2. a chance of 50% or more is right at least 70% of the time and finds at least half of the snowy mornings, and
3. its average chance is between 0.8 and 1.25 times what was seen.

Also reported, deciding nothing: all places, each winter, and bands of height. The map covers only the bands where the average chance is between 0.67 and 1.5 times what was seen, or where snow was seen on under 1% of mornings and the model says under 2%.

**Check first.** At the 97 sites the new code must give the same chances as the code of the live run.

## Part 2: finer than 3 km

A circle is snowy when 5% of it is, so a map of circles shows too much white. The second step asks which 500 m cells inside a snowy circle hold the snow.

**Taught** by Sentinel-2 cells of 2021 to 2024, only where the circle around the cell was snowy. It sees the cell's height, its height above the circle's mean, slope, aspect, time of year, and NOAA's forecast at the circle (snow lying, new snow, warmth). The chance for a cell is the circle's chance times this one. One set of model settings, those of `protocol.json`, and no choice between versions.

**Rivals** on 2025 and 2026: `flat`, the circle's chance times one number for every cell (how much of a snowy circle was white in 2021 to 2024), and `height`, the same with a number for each 100 m of height.

**It is used for the map** if it has clearly less error than both on all cells at 1,800 m or more, and an average chance between 0.8 and 1.25 times what was seen. If not, the map shows circles and says so.

## What it will not show

One day ahead only. The longer leads (`docs/LEAD_TIMES_RESULTS.md`) were taught on satellites that have stopped. Snow on the ground, not how much falls. Research, not a warning and not travel or safety advice.
