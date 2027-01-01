# Snow that has yet to fall, two and three days ahead: results

1 January 2027. Rules in `SNOW_MAP_FRESH_DESIGN.md`, committed before any score. **The new version missed one of its rules at both leads, so the map stays as it is.**

## What was tried
ECMWF's forecast was added to what the map already uses (NOAA's forecast, the satellites and the terrain), with and without the upper air. On seven winters, each scored by models that never learned from it, ECMWF's surface forecast did best: 8% less error than the present map on fresh mornings at two days and 9% at three, better in all seven winters. That version was chosen, taught and committed before 2025 and 2026 were opened.

## The check on 2025 and 2026 (Sentinel-2, places at least 6 km from every site)
Fresh mornings are those on which the satellites alone give snow less than 50%. Less error is against the present map, with 95% ranges.

| | two days, now | two days, new | three days, now | three days, new |
|---|---|---|---|---|
| fresh: finds | 41% | 54% | 45% | 58% |
| fresh: right | 82% | 80% | 80% | 74% |
| fresh: less error | | 11% [-11, 25] | | 5% [-30, 22] |
| all mornings: less error | | 6% [-13, 18] | | 5% [-23, 20] |
| squares: less error | | 3% [-1, 7] | | 1% [-6, 5] |

The rule asked for a range above zero on fresh mornings. It is not, at either lead. The other five rules were met.

Against NOAA given the terrain, fresh mornings: 14% [0, 35] less error at two days (the range starts just below zero) and 10% [-16, 25] at three. No lead on fresh snow may be claimed at these leads. Against ECMWF given the terrain it is 27% at both, ranges above zero ([2, 57] and [13, 44]).

## Trying to break it
- A few storms decide it. The week of 12 August 2026 gives the largest gain. A storm forecast for 4 July 2026 that mostly did not come takes much of it back: at three days the new version expected 490 snowy places, the present map 243, and 54 were seen.
- At two days both winters agree (11% each). At three days 2026 gives only 1%.
- The new version is better in 25 of 44 weeks at two days and 17 of 44 at three.
- It gives more snow: part of what it finds is bought with more false calls.
- 2025 and 2026 have been used before, so a pass here would not have been blind either.

## What comes next
The gain in the earlier winters is steady and small, and two winters hold too few storms to confirm it. Winter 2027 can: score this version beside the map, without showing it, and change over only if it holds.

## Files
- `scripts/data/ecmwf_near.py` fetches the forecasts; `scripts/map/fresh.py` does the rest. Scores: `data/map/fresh_building_{2,3}.json`, `data/map/fresh.json`. Models: `models/map/fresh_{2,3}.pkl.xz`.
- The daily job's side (ECMWF in `tomorrow.py`, with a fallback) was written but never run. It is in commit 8751590 and was taken out again.
- 2023 was left out of the teaching because ECMWF's open archive refused requests for its first half.
