# Round 3 results

Design, committed before any score: `docs/ROUND_3_DESIGN.md`. All numbers: `data/practice/round3.json`, from `scripts/data/round3_run.py`. Development winters only. 2025 and 2026 were not read, and the protocol is unchanged.

"Error removed" is the share of a rival's Brier error that the model takes away on winters it never saw. Brackets are 95% intervals from resampling whole winters.

## In short

1. The current snow rule (`strict`) finds 12% of the mornings on which Sentinel-2 shows snow on at least 5% of a site. The `wide` rule finds 77%.
2. With the `wide` rule the model is clearly ahead of every rival, in the four recent winters as well.
3. The new inputs help on both rules. `maloti_3_aqua` is the best model.
4. The gain is confirmed by Sentinel-2, which no model was trained on.

## Against each rival, 24 winters

| `maloti_3_aqua` against | `strict` rule | `wide` rule |
|---|---|---|
| NOAA's own snow forecast (`raw_forecast`) | 26.8% [18.3, 33.9] | 47.5% [41.6, 52.6] |
| Best satellite-only model (`satellite_3`) | 9.5% [4.8, 14.1] | 14.8% [12.3, 17.1] |
| Round 2 model (`maloti`) | 3.5% [1.2, 5.4] | 7.6% [5.4, 9.5] |

Snowy site-mornings: 2,818 of 261,243 under `strict`, 14,321 under `wide`.

Without Aqua, `maloti_3` beats `maloti` by 1.6% [0.4, 2.7] under `strict` and 4.4% [3.4, 5.5] under `wide`. By the design's rule it replaces `maloti` on both.

## The four recent winters, 2021 to 2024

| `maloti_3_aqua` against | `strict` rule | `wide` rule |
|---|---|---|
| NOAA's own snow forecast | 7.7% [-9.3, 14.1] | 36.6% [27.7, 41.9] |
| Best satellite-only model | 6.4% [1.8, 8.4] | 14.4% [13.9, 14.9] |

Under `wide` it was better in all four winters against every rival. An interval drawn from only four winters is rough and likely too narrow.

Snow did lie for less time in these winters. Aqua shows it as well as Terra: under `strict`, a snowy site was still snowy the next day 20% of the time in Aqua's record, against 37% in 2003 to 2019. Terra's agreement with Sentinel-2 was also steady from 2018 to 2024. So a fault in Terra is an unlikely cause.

## The referee: Sentinel-2

17,575 clear site-mornings in six winters (2018, 2019, 2021 to 2024), 1,671 of them snowy. Models trained on the `wide` rule:

| `maloti_3_aqua` against | Error removed |
|---|---|
| NOAA's own snow forecast | 40.6% [14.1, 53.8] |
| Best satellite-only model | 30.5% [21.7, 40.9] |
| Round 2 model (`maloti`) | 4.9% [-0.7, 10.7] |

- What terrain adds, like for like (`maloti` against `satellite_weather`, which differ only in terrain): 15.3% [10.9, 18.9] here, 5.2% [4.1, 6.4] on Terra `wide`.
- Ranking (ROC AUC): 0.969, against 0.867 for the best satellite-only model and 0.565 for NOAA's own snow.
- The gain of round 3 over round 2 is not settled by Sentinel-2 alone.

## Which inputs helped (added to `maloti` one group at a time)

| Group | `strict` | `wide` |
|---|---|---|
| Snowfall and warmth since the last look | 0.9% [-0.4, 2.0] | 4.1% [3.1, 5.1] |
| Aqua's afternoon look | 2.7% [0.5, 4.3] | 4.4% [2.6, 5.8] |
| Nearby sites' looks | 0.5% [-0.1, 1.0] | 0.5% [0.3, 0.8] |
| The 0.1 threshold look | 0.0% [-0.2, 0.2] | 0.0% [0.0, 0.0] |

The 0.1 threshold look adds nothing and can be dropped.

## Added afterwards: rivals that see the same satellites

The design's `satellite_3` rival does not see Aqua and `satellite_weather` lacks all the new inputs, so both comparisons above flatter `maloti_3_aqua`. Two like-for-like rivals were added after round 3 was scored: `satellite_3_aqua` (every satellite input, no forecast) and `no_terrain_3_aqua` (everything, worked out at the forecast model's own ground height, without slope or aspect). On the `wide` rule, from `data/practice/main_scores.json` (`scripts/data/main_scores.py`):

| `maloti_3_aqua` against | 24 winters | Unseen places | 2021 to 2024 | Sentinel-2 |
|---|---|---|---|---|
| NOAA's own snow forecast | 47.5% [41.6, 52.6] | 46.9% [40.9, 52.0] | 36.6% [27.7, 41.9] | 40.6% [14.1, 53.8] |
| Satellites alone, Aqua included | 10.3% [8.2, 12.6] | 9.8% [7.5, 12.2] | 9.6% [7.9, 12.4] | 27.9% [17.7, 39.1] |
| Same model without terrain | 5.5% [4.5, 6.5] | 5.4% [4.2, 6.6] | 5.8% [3.8, 7.2] | 14.6% [11.7, 17.4] |

These are the numbers on the website. On 28 December 2026 Jack made the `wide` rule the main one.

## Limits

- The two rules ask different questions, so their percentages are not a before and after. Part of the rise comes from the target being easier: smaller snow covers are more common and last longer.
- The `wide` rule was picked with Sentinel-2 in view. 29% of its snow mornings have less than 5% snow by Sentinel-2, most of them with some snow.
- Forecast chances are too low against Sentinel-2: 6.4% on average, while snow was there on 9.5% of mornings. The ranking is good but the level needs work before anyone uses the numbers.
- Sentinel-2 applies its own cloud mask and the same 0.4 rule on 500 m averages. It is a better look, not ground truth. No ground station has been used.
- The design was chosen on development winters. Only the test winters can confirm it.
- Terra and Aqua are at the end of their lives. Live use needs VIIRS and a check that the scores carry over.
