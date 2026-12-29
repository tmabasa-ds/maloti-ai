# ECMWF input 1: results

Rules, committed first: `docs/ECMWF_INPUT_1_DESIGN.md`. Choice, committed before the exam: `data/practice/ecmwf_input1_choice.json`. Numbers: `data/practice/ecmwf_input1.json`. 2025 and 2026 were not read. The live site and both models are unchanged.

**Adding ECMWF's main forecast did not improve our models.** Keep them as they are.

## Snow on the ground: no gain found, so not scored on 2021 to 2024

2016 to 2019, each winter held out (40,121 clear mornings, 1,510 snowy). Change in error against our model; plus means less error.

| `few` | `more` | `inside` | `recal` (no ECMWF) |
|---|---|---|---|
| -8.2% | -14.6% | -7.0% | -1.0% |

Every version was worse, mostly because of 2016. ECMWF beat NOAA on this target when each forecast stood alone (`docs/AI_WEATHER_1_RESULTS.md`), but our model already sees recent satellite looks, and ECMWF added nothing to those.

## Snowfall: no difference

On 2016 to 2019 only `inside` beat our model, by 0.3%, so it was the choice. On 2021 to 2024, one look:

| | Less error than our model | |
|---|---|---|
| Our record (32,156 windows, 651 snowfalls) | -0.5%, winters [-2.5, 1.1], weeks [-1.8, 1.0] | not met |
| Sentinel-2 (9,761 windows, 567 snowfalls) | +0.3%, [-1.2, 1.5], [-1.1, 2.4] | not met |

- It expected 459 snowfalls where 651 were seen. Our model expected 487, so the level problem got slightly worse.
- On 80 storms reported by people since 2016, both found the same share: 37.5% in their highest 5% of days and 56% in their highest 10%.

## What this does and does not show

- The intervals are narrow, so on this record a gain of more than about 2.5% from this recipe is unlikely.
- ECMWF's forecast was there for only 4 of the 20 winters the model learned from. More winters could allow it to learn more. ECMWF's ensemble was not tried, for lack of winters.
- 2021 to 2024 has been used many times. That makes a gain there hard to trust, but here there was none to explain away.

A second global forecast is not what limits these models. The known weak points are the level of the snowfall chances, light falls, and snow that melts before a satellite sees it.
