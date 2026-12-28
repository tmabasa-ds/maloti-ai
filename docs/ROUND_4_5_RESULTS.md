# Rounds 4 and 5: results

Designs, each committed before its scores: `docs/ROUND_4_DESIGN.md`, `docs/ROUND_5_DESIGN.md`. Numbers: `data/practice/round4.json`, `data/practice/round5.json`. Development winters only. 2025 and 2026 were not read, and the protocol is unchanged.

"Error removed" is the share of a rival's Brier error the model takes away on winters it never saw. Brackets are 95% intervals from resampling whole winters.

## In short

1. The Terra snow map calls most heavy snow "cloud". Of 582 site-mornings when Sentinel-2 saw snow on more than half the ground, Terra gave a label on 3. Of 247 such mornings seen by Landsat between 2000 and 2019, Terra gave a label on none.
2. A reader that uses the measurements under the cloud mask recovers most of that snow.
3. The round 5 model removes 31% [26, 40] of the published model's error on Sentinel-2 and 27% [10, 45] on Landsat.
4. **It did not pass the rule set for it in full.** One of the four conditions failed: its average chance is further from Landsat's average, not closer.

## The snow reader

On winters the reader did not see:

| Label against | Snow mornings found | Right when it says snow | Agreement |
|---|---|---|---|
| Sentinel-2, Terra product | 32% | 71% | 0.28 |
| Sentinel-2, snow reader | 69% | 94% | 0.67 |
| Landsat, Terra product | 14% | 34% | 0.11 |
| Landsat, snow reader | 65% | 86% | 0.59 |

Agreement is hits divided by hits, misses and false alarms. A snowy morning without a label counts as a miss. Landsat was never used to teach anything. Snowy site-mornings in the 24 winters rise from 14,321 to 23,735.

## The models

Round 4 (`maloti_4`, repaired label and looks) removed 21% [14, 29] of the published model's error on Sentinel-2 and 15% [-7, 38] on Landsat. Not accepted. A two-number correction of the published model did worse than it on Landsat (-22% [-41, -0]).

Round 5 added the amount of snow at the last reading, the melt and snowfall forecast since, and the reading before. The deeper-tree candidate had the lowest error on the repaired label and was the only one judged.

| Round 5 model against | Repaired label, 24 winters | Sentinel-2, 6 winters | Landsat, 20 winters |
|---|---|---|---|
| Published model | 35.9% [31.5, 39.8] | 31.1% [25.6, 39.6] | 27.3% [9.9, 45.5] |
| NOAA's own snow forecast | 73.6% [66.8, 78.7] | 56.2% [31.6, 68.1] | 49.3% [34.2, 62.3] |
| Satellites alone | 42.6% [38.8, 46.8] | 45.9% [33.2, 60.2] | 51.6% [30.1, 68.8] |
| Same model without terrain | 14.6% [12.3, 16.6] | 16.7% [14.9, 19.0] | 18.0% [8.7, 27.3] |

The first two rivals without terrain and without a forecast had shallower trees than the chosen model, which flattered it (20% and 45% on the repaired label). The table uses rivals refitted with the same trees and the same satellite inputs. The published model was trained on the old label, so its first column mostly shows the change of label; the two outside satellites are the fair test.

At places left out of training, with everything within 15 km: 72.6% [65.8, 77.8] against NOAA's forecast, 41.0% [36.9, 45.3] against satellites alone, 13.0% [10.6, 15.4] from terrain, on the repaired label. The snow reader itself did learn from all sites.

## Average chance against what was seen

| Mornings | Snow seen | Published model said | Round 5 model said |
|---|---|---|---|
| Sentinel-2, all | 9.5% | 6.4% | 8.5% |
| Sentinel-2, Terra gave a label | 4.2% | 4.2% | 4.6% |
| Sentinel-2, Terra blank | 51.9% | 23.9% | 39.7% |
| Landsat, all | 3.3% | 3.9% | 4.4% |
| Landsat, Terra gave a label | 0.7% | 2.7% | 2.3% |
| Landsat, Terra blank | 29.2% | 16.7% | 26.2% |

The failed condition is the "Landsat, all" row. Within each Landsat group the new model is closer. The published model's average lands nearer because it is too high in one group and too low in the other, and the two cancel.

Landsat's average is also likely too low, for the reason both designs gave in advance: its cloud mask throws out snow too. On mornings the snow reader calls clear, snow is on the ground 1.6% of the time where Landsat 5 or 8 kept the site, and 13% to 19% of the time where its mask dropped it. Some of those mornings are part cloudy, when snow is more likely anyway, so this supports the explanation without proving it. This check was made after the scores were seen.

## Limits

- Chances on heavy snow mornings are still too low: 40% said, 52% seen.
- Landsat was used to judge twice, and pictures from the first time suggested the second design. Only the test winters can confirm this model.
- The reader learned from six winters, all since 2018. Landsat supports it back to 2000.
- NOAA's own forecast is a weak rival for snow lying on the ground two days after a satellite look. The satellites-alone and no-terrain rivals are the harder ones.
