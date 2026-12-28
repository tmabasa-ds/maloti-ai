# Round 6: sharper chances

Written and committed before any round 6 model was fitted or scored. Development winters only. The test winters are not read and nothing is locked.

## Where round 5 ended

The round 5 model passed three of the four conditions set in round 4. It missed the fourth: on Landsat's mornings its average chance was 4.4%, against 3.3% seen, and the published model's 3.9% was closer. Jack decided on 28 December 2026 not to switch to a model that missed a check. The checks stay exactly as they are.

## Why the average runs high there

Compared with our own snow record, on every morning Landsat passed over and the snow reader called clear:

| How much of the site Landsat kept | Site-mornings | Model said | Our record |
|---|---|---|---|
| Under 30% | 1,963 | 25% | 29% |
| 30% to 70% | 8,249 | 11.8% | 12.0% |
| At least 70% (the mornings that count) | 11,694 | 3.7% | 2.8% |

Over all mornings together the model's average is right (9.2% said, 9.3% seen). Landsat's own cloud mask keeps bare mornings more often than snowy ones. A model that is unsure on a morning gives it a middling chance, and the mask then tends to keep that morning if it turned out bare. So lowering every chance would be the wrong repair: it would spoil the average everywhere else. The honest way to close the gap is a model that is less often unsure.

## What is tried

All three use the round 5 inputs, labels and held-out winters.

1. `trees`: the deeper boosted trees alone. The logistic half of the blend cannot represent melt or thresholds and may blur the chances.
2. `daily`: `trees`, plus what the reader made of each of the five latest days on its own (chance of cloud, chance of snow, amount), clear or not. Until now a morning the reader called cloudy told the model nothing.
3. `daily_wide`: `daily` with larger trees (800 rounds at 0.03, 63 leaves, at least 100 rows in a leaf), each split choosing from a random 30% of the inputs, averaged over three seeds.

## Choosing and judging

- **Choice:** lowest Brier error on our own snow record over the 24 held-out winters. Neither Landsat nor Sentinel-2 is looked at to choose.
- **Judging:** the round 4 conditions, unchanged. Against the published model, on Sentinel-2 and on Landsat: error removed with a 95% interval above zero, and an average chance closer to how often snow was seen.
- **One look.** The chosen model is judged once. No setting is changed afterwards to pass, and if it misses, the published model stays and that is reported.
- Landsat has been used to judge twice before, so a pass is weaker evidence than a first look would be. Only the test winters can confirm it.
