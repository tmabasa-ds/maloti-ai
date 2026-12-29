# ECMWF input 1: does ECMWF's forecast help our models?

Written and committed before any model with ECMWF's forecast in it was fitted. Jack approved the test on 29 December 2026. Nothing is locked, the live site and both models stay as they are, and the test winters, 2025 and 2026, are not read.

## How much a gain here can prove

**Not much on its own, and this is said before the scores.** The winters 2021 to 2024 have judged round 7, Snowfall 1 and AI weather 1. The idea itself came from AI weather 1, which scored ECMWF on eight winters, these four among them, and found it better than NOAA for snow on the ground. So those winters helped to suggest the very change they now judge, and a gain is likely to look somewhat larger than it is.

- **A clear gain** means: worth carrying as a candidate into the next winters nobody has seen. It does not mean the live model should be replaced on this evidence, and it is not a new proof of skill.
- **No clear gain** means: not shown with four winters. It would not show that ECMWF is useless.
- **Only new winters can prove it**: 2027 as it happens, or 2025 and 2026 if Jack ever opens them.

## What goes in

ECMWF's main forecast, 00 UTC the day before, worked out at the site's real height exactly as in `docs/AI_WEATHER_1_DESIGN.md`. It exists for 2016 to 2019 and 2021 to 2024. The ensemble is left out: it covers only two winters before 2020, too few to choose anything on.

On a day without an ECMWF run, our own chance is used unchanged, as it would have to be in daily use.

## What is tried

For each target, snowfall (`blend_days`) and snow on the ground (`alike`), called `ours`:

- `few`: a logistic curve on our chance (as log odds) and ECMWF's snow in the run; for snow on the ground also its running snowpack.
- `more`: `few`, plus ECMWF's mean temperature, its melt, and its snow on each of the three days before.
- `inside`: our own model refitted with the inputs of `more` among its inputs, blank before 2016. For snowfall only its tree half can take blanks, so the linear half stays as it is.
- `recal`: our chance alone through the same curve. Not a candidate. It shows how much comes from recalibrating rather than from ECMWF.

`few`, `more` and `recal` learn from our chances for winters our model did not see.

**The choice** is made on 2016 to 2019, each winter held out in turn: lowest Brier error among `few`, `more` and `inside`. If none beats `ours` there, the answer for that target is "no gain found" and 2021 to 2024 is not scored for it. The choice is committed before 2021 to 2024 is scored.

## The scores

The chosen version learns from winters up to 2019 and is scored once on 2021 to 2024, against `ours`. Snowfall uses the windows of Snowfall 1; snow on the ground uses clear mornings. **It helps** if both hold:

1. less error on our own record, with both 95% intervals (resampling winters, and calendar weeks) above zero;
2. the same on Sentinel-2.

Reported and not deciding: Landsat 2021 to 2024 for snow on the ground, `recal`, the number of snowfalls expected against seen, results by winter, and the storms reported by people since 2016 (share found in the highest 5% and 10% of days, as in `docs/SNOWFALL_DATES_DESIGN.md`).
