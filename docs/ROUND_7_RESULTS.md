# Round 7: results of the fresh exam

Rules, committed before any exam image was opened: `docs/ROUND_7_DESIGN.md`. Choice, committed before the exam: `data/practice/round7_choice.json`. Numbers: `data/practice/round7.json`. The test winters, 2025 and 2026, were not read, and nothing is locked.

Added later on 29 December: `docs/HOSTILE_REVIEW.md` judges this result against a tougher NOAA rival, with wider ranges. Use its numbers for any public claim.

**Accepted.** The model `alike` met all four conditions on the first and only look.

## The choice

Error on our own snow record for 2000 to 2019, each winter held out in turn (Brier, 189,756 mornings): `wide` 0.01415, `weather` 0.01430, **`alike` 0.01408**, `weather_alike` 0.01422. Readings from sites at similar heights help a little. Giving each past day's weather on its own does not.

## The exam

Winters 2021 to 2024. Every model and the snow reader learned only from 2000 to 2020.

| `alike` | Landsat, 5,916 mornings | Sentinel-2, 11,867 mornings |
|---|---|---|
| Error removed from the published model | 43.3% [32.1, 66.2], met | 43.4% [40.3, 46.9], met |
| Snow seen | 2.40% | 12.25% |
| Published model said | 3.22% | 7.80% |
| `alike` said | 3.10%, closer, met | 10.48%, closer, met |

| Error removed from | Landsat | Sentinel-2 | Own snow record |
|---|---|---|---|
| NOAA's own forecast | 55.2% [46.6, 72.0] | 66.8% [50.3, 74.0] | 72.7% [59.8, 80.1] |
| Satellites alone, same trees | 60.2% [44.6, 68.1] | 43.1% [22.0, 62.8] | 29.6% [22.3, 43.6] |
| Same model without terrain | 30.3% [5.9, 54.4] | 13.9% [12.1, 15.4] | 14.0% [10.5, 16.5] |

It did better than every rival in all four winters, on all three. On mornings with snow on more than half the ground it said 88% (Landsat, 104 mornings) and 85% (Sentinel-2, 517). The published model said 49% on both.

## How to read it

- **The Landsat average was met by a small margin**, 0.12 percentage points. Resampling whole winters puts that margin between -0.76 and +0.97, and the new model is closer in 59% of the resamples. The other three conditions were met clearly.
- Four winters are few, so the ranges are rough. Landsat saw 142 snowy mornings in them.
- Chances are still too high on Landsat between 20% and 100%, and too low on Sentinel-2 between 1% and 50%. The two satellites disagree partly because Landsat's own cloud mask drops snowy mornings.
- The inputs were designed in rounds 3 to 6 with these winters among the development winters, scored on MODIS and Sentinel-2. Only Landsat was fresh. A blind test needs 2025 and 2026.
- Rounds 5 and 6 missed a condition on Landsat 2000 to 2019. Those results stand. `alike` was not judged on those images.

## Checks on the exam itself

- With and without the exam winters loaded, every input for 2000 to 2019 is identical, for the new model and the published one.
- Scrambling all satellite values from the day before the forecast day onward changes no input. Scrambling from two days before does, as it should: that is the newest image the models may use.
- The two Landsat archives agree on snow or no snow on 99.96% of 2,335 shared clear mornings in 2018 and 2019. Only 19 of those had snow in either.
- Four of 126 Landsat scenes from 2022 could not be read, three because their files are damaged in the archive, and were left out by name.
