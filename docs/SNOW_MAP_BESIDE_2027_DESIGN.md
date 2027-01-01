# The ECMWF version beside the map, winter 2027: rules

Written on 1 January 2027, before any morning it covers. The version that missed one rule on 2025 and 2026 (`SNOW_MAP_FRESH_RESULTS.md`) gives its chances every day beside the map, unseen by the site, and is scored once after the winter.

## Apart from everything else
- The live run's rules, files and record are not touched: this has its own workflow (`beside.yml`), script (`scripts/map/beside.py`) and branch (`beside`). It reads the branches `live` and `map` and writes neither.
- The site never reads the branch `beside`, and nothing on the site mentions this before the score is read. The branch is public, as the repository is.

## What is kept each day
For the mornings two and three days after the newest run, at each of the 8,989 places: the chance from the map as it is (`now`), the version with ECMWF (`new`), the satellites alone, NOAA given the terrain, and ECMWF given the terrain. The models are frozen: `circles_{2,3}` and `fresh_{2,3}` with the fingerprints in `models/map/`. Each file states the fingerprints. A file is made once and never replaced. It counts only if its commit on the branch is dated before 00:00 UTC of the day before the morning it is for.

If ECMWF's run is missing, `new` is `now`, the file says so, and the day is scored like any other. A day with no file is left out for every version, and the number of such days is reported.

## Scoring, once
- Mornings: 1 May to 30 September 2027. Read once, after 10 October 2027. Progress may be watched only as the number of files, never as a score.
- Judge: Sentinel-2, as in `SNOW_MAP_DESIGN.md`: places above 1,800 m and at least 6 km from every site. `Fresh` mornings are those on which the satellites alone give snow less than 50%. Brier score; 95% ranges from redrawing whole weeks 2,000 times.
- Each lead is decided by itself.

**Enough snow.** At least 1,000 fresh snowy mornings (places times days) from at least five different weeks. With less, there is no verdict.

**A claim** that the new version is better at fresh snow needs 2027 alone: less error than `now` on fresh mornings with the whole range above zero.

**Changing the map** needs all of these:
1. 2027 alone: less error than `now` on fresh mornings;
2. 2025, 2026 and 2027 together: the same, with the whole range above zero;
3. 2027: fresh mornings find at least as many as `now`, and are right at least 70% of the time;
4. 2027: less error than `now` on all mornings, and an average chance between 0.8 and 1.25 of what was seen;
5. without the best single week of 2027, the error on fresh mornings is still no more than that of `now`.

If the answer is anything else, the map stays. The same rules may then be read once more after winter 2028, with 2028 added, and not again.

## Limits known now
- 2025 and 2026 were already seen when rule 2 was written, and they lean towards the new version. So passing rule 2 supports a change to the map and never a public claim.
- The test is weak. If the gains of 2025 and 2026 (11% and 5%) are the true ones, the range for three such winters would clear zero about one time in three at two days and less than one in ten at three days. No verdict is the likeliest outcome, and it would not show that ECMWF does not help.
- ECMWF plans to change its rain units in 2027. The reader knows both and stops on any other.
- Nothing is learned or tuned on these mornings.

## To read the score
In a full clone with the branch `beside` checked out next to it, after `scripts/map/sentinel2_box.py` has read the winter of 2027: `python scripts/map/beside.py score --store beside --box s2_2027.npz --before "fresh_judged{lead}.pkl" --out data/map/beside.json`. It refuses to run before 11 October 2027 or twice. The judged mornings of 2025 and 2026 are in the project files, folder `beside-2027`, with these fingerprints:

- `fresh_judged2.pkl`: `4fc1cc68cd03def3ac8baf16a1cdc2e2877db0a48e903314194509d3888bcfc5`
- `fresh_judged3.pkl`: `60cab88ca36534a7c6cddd81e6d16d14d6c85a8ac0792034fd0c431e0dbb7e35`
