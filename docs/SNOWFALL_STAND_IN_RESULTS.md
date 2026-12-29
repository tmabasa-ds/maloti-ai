# Snowfall against ECMWF's reconstructed weather, 2000 to 2015: results

29 December 2026. Rules: `SNOWFALL_STAND_IN_DESIGN.md`, committed before any score. Numbers: `data/practice/snowfall_stand_in.json`. 2025 and 2026 not read.

**Verdict by our own rules: this does not show that we beat ECMWF's forecast.** The stand-in turned out to be an easier rival than the real thing.

| Condition | Result | Met |
|---|---|---|
| Clear gain over the best ERA5 rival, 2000 to 2015 | 9% less error [4, 15], better in 15 of 16 winters | yes |
| Level right | 0.97 expected per snowfall seen | yes |
| Stand-in as hard as ECMWF's real forecast, 2016 to 2022 | ERA5 has 7% **more** error [-3, 19], worse in 5 of 6 winters | **no** |

134,780 windows, 2,381 snowfalls on 322 closing days, our own record only.

## What it does show
- Our way of joining NOAA's forecast to ECMWF's reconstructed weather beats that weather used alone, in winters not used to choose the recipe.
- It is **not** clearly better than NOAA's forecast alone: 5% [-3, 14]. Much of the gain may be NOAA's.
- ERA5 is about 31 km, ECMWF's main forecast since 2016 about 9 km. The coarser grid is a likely reason it is easier here; that is not tested.

## What this means for the 2007 to 2015 forecasts in the tape queue
What we ask TIGGE for is the control member of ECMWF's **ensemble**: about 50 km until January 2010 and 32 km until March 2016. ECMWF's main forecast then was
25 km, later 16 km (ECMWF, https://www.ecmwf.int/node/25705). So those winters hold an older and coarser ECMWF, much like ERA5. A win there would again not
be a win over today's ECMWF. They remain useful for teaching a model and as supporting evidence, not as the deciding test.

At the pace of 18 to 29 December (12 files in 10 days, two requests held at a time) 47 requests take 4 to 6 weeks. If the true lead is what 2021 to 2024
showed, a simulation gives nine such winters about a 4 in 10 chance of a clear yes, and 13 winters about 7 in 10 (60 repeats, so rough).

## The queue
`ecmwf_earlier.py` now asks for a whole winter at a time, 11 requests in place of 47. Whether that is faster is a guess: ECMWF says requests that touch several
tapes can take longer. With two at a time it pays off if a winter waits less than about nine days. If ECMWF refuses the size, it goes back to months by itself.

## What would settle it
Forecasts from today's ECMWF for winters nobody has scored: the 2027 winter, with our chances published each day before the snow, or the test winters if they are ever opened.
