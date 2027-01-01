# The map two and three days ahead, and snow that has yet to fall: rules before scores

Written and committed on 1 January 2027, before any idea below was scored on any winter.

**The fault.** Two and three days ahead, where the satellites alone expect bare ground, the map only ties with NOAA's forecast given the terrain (`docs/SNOW_MAP_DAYS_RESULTS.md`). That was seen on 2025 and 2026, so those winters showed us where to look. **This is not a blind test**, and the winters have now been scored several times.

## The idea

ECMWF's main forecast and the air above the mountains (temperature, moisture, freezing level, wet bulb and wind pushed up the slopes), as in Snowfall 3, beside what the circles already know. The run is that of 00 UTC on the day of NOAA's run.

Opinions, taught at the 97 sites at each lead with the circles' own settings:

- `now`: what the circles know today;
- `ecmwf`: that, and ECMWF's rain, snow, warmth and snowpack at the real height (`ecmwf_rival.PLAIN`);
- `air`: that, and ECMWF's air at hours 42 and 54 (two days) or 66 and 78 (three days);
- `now+ecmwf`, `now+air`: the odds of `now` and the other averaged.

ECMWF is at hand for 2016 to 2019, 2021, 2022 and 2024, so these seven winters teach. Changed at 08:00 UTC, still before any score: 2023 was on this list, but the only open copy of its first half refuses most requests.

## The choice, on those seven winters

Each winter is scored by models that did not learn from it, on our own record. `Fresh` means that the satellites alone give snow less than 50%. Chosen is the one with the least error on fresh mornings, summed over both leads, out of those which

- have less error than `now` on fresh mornings in at least five of seven winters at both leads, and
- have no more error than `now` on all mornings at either lead.

If none does, 2025 and 2026 are not opened and the map stays as it is.

## The check, 2025 and 2026, once

The chosen opinion, taught on the seven winters, against the map as it is now. If it is an average, `now` is the circles' model the site uses today, which learned from ten winters. Judged by Sentinel-2 at places 6 km or more from every site and 1,800 m or higher, and on the 500 m squares with the second step unchanged. A lead changes only if all of these hold at that lead:

1. fresh mornings: less error than now, with the 95% range from redrawing whole weeks above zero;
2. fresh mornings: finds at least as many, and is right at least 70% of the time;
3. all mornings: less error than now;
4. the average chance is between 0.8 and 1.25 times what was seen;
5. the squares: less error than now, and the area expected is between 0.8 and 1.25 times the area seen.

Reported, deciding nothing: NOAA with the terrain, and `ecmwf_terrain`, ECMWF given the terrain and the same learning. **A lead on fresh snow over either is claimed only if its 95% range is above zero.**
