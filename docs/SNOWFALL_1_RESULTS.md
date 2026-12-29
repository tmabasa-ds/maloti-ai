# Snowfall 1: results

Rules, committed before any model was fitted: `docs/SNOWFALL_1_DESIGN.md`. Choice, committed before the exam: `data/practice/snowfall1_choice.json`. Numbers: `data/practice/snowfall1.json`. The test winters, 2025 and 2026, were not read. Nothing is locked and the live site is unchanged.

**It did not succeed under the written rules: four of five conditions were met.** It forecasts fresh snow clearly better than NOAA's own snowfall, but expected too few snowfalls in 2021 to 2024.

"Snowfall" here means bare ground that turned white by the next clear look, at most 7 days later. Snow that melted unseen is not counted.

## The choice

Error over 172,721 windows with 2,706 snowfalls, 2000 to 2019, each winter held out in turn (Brier): `linear` 0.00815, `trees` 0.00794, `blend` 0.00792, **`blend_days` 0.00785**.

## The exam, 2021 to 2024, one look

| Condition | Result | |
|---|---|---|
| 1. Beats NOAA's snowfall, own record (32,156 windows, 651 snowfalls on 74 dates) | 26.8% less error, winters [20.4, 31.6], weeks [17.1, 36.0] | met |
| 2. Beats time of year and height | 39.9% less, [24.5, 60.2], [25.8, 52.5] | met |
| 3. Beats NOAA's snowfall on Sentinel-2 (9,761 windows, 567 snowfalls on 34 dates) | 16.7% less, [1.4, 31.4], [3.5, 28.2] | met |
| 4. Beats NOAA's snowfall at places it never saw | 25.3% less, [18.1, 31.0], [14.9, 35.0] | met |
| 5. Expects 0.8 to 1.25 times the snowfalls seen | 487 expected, 651 seen: 0.75 | **missed** |

When it said 50% or more, snow came 79% of the time (322 windows). Those windows held 39% of all snowfalls. For NOAA's snowfall, calibrated the same way, the figures are 68% and 27%.

## Why the fifth was missed

The shortfall is mostly 2022 (108 expected, 211 seen) and 2023 (113, 172). In 2021 it expected slightly too many (178, 157). On 2000 to 2019, held out, the model's total is right, but single winters range from half the snowfalls seen to more than twice. Drawing four of those winters at random gives a ratio of 0.75 or lower about 7% of the time, and one outside 0.8 to 1.25 about 18% of the time. So this may be chance, or a real change since 2020, for instance NOAA's switch from its reforecast to its live archive. Four winters cannot tell the two apart. The miss stands either way. These figures were worked out after the exam and changed nothing.

## Reported whatever they show

- **Against the same model without terrain:** 15.6% less error [11.5, 20.8] on our record, 8.4% [4.5, 15.3] on Sentinel-2.
- **Against a simple height correction** (NOAA's rain and temperature moved to the site's real height, nothing learned beyond calibration): 11.8% less [4.0, 21.0] on our record. On Sentinel-2 6.0% [-6.6, 15.9], not clear. Much of the gain over NOAA comes from knowing the height.
- **Ground already partly white:** 50 snowfalls. No clear gain over the height correction (-1.1%). The first version is for bare ground.
- **5-point rule instead of 10:** 25.9% less error than NOAA's snowfall, about the same.
- **2000 to 2019, held out:** 20.1% [12.8, 27.0] less error than NOAA's snowfall, better in 18 of 20 winters.
- **The record itself:** at closing looks that Sentinel-2 also saw clearly, 200 of 205 recorded snowfalls had snow on Sentinel-2. In 34 windows recorded as none, Sentinel-2 saw snow; those can also be snow too thin for the 10-point rule.

## The station check

Bethlehem, Barkly East and Shaleburn reported snow on 27 station-days, and 26 had a forecast to check. On 25 of 26, the chance for the study sites above the station was among the highest 5% of days. **NOAA's snowfall also scored 25 of 26**, so this supports the snowfall signal and does not separate the two models. The station towns only report large storms, and a day without a report proves nothing.

## What still cannot be checked

- **How often it really snows.** Snow that melts under cloud is missed.
- **The exact day.** Windows of 3 days or more hold 566 of the 651 snowfalls, so the record rarely names the day. One-day windows hold only 13.
- **False alarms.** A high chance with no snow seen may be a wrong forecast or snow that melted.
- **Depth, water content, and snow on snow.**

Professor Grab's dated list for 2003 to 2016 would test the first two over many winters. Mountain station records, with temperature and rainfall or snow depth by the hour, would test all but the last in the winters they cover.

## Next

Added later on 29 December: the forecast was then checked against 131 reported storms (`docs/SNOWFALL_DATES_RESULTS.md`). It showed no gain over NOAA there.

The level needs fixing before chances like these are shown to anyone. A fix has to be designed on 2000 to 2019 and cannot be proved again on 2021 to 2024, which this exam has used. Grab's dates or station records would be a fresh judge.
