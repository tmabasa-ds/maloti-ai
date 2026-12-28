# Round 6: results

Design, committed before any score: `docs/ROUND_6_DESIGN.md`. Numbers: `data/practice/round6.json`. Development winters only. 2025 and 2026 were not read, and nothing is locked.

**Not accepted.** The model met three of the four conditions and missed the fourth again, by 0.02 percentage points. The published model stays. As the design says, no setting was changed after this look.

Error on our own snow record (Brier): `trees` 0.01894, `daily` 0.01763, `daily_wide` 0.01728, round 5 0.01972. `daily_wide` was chosen on that and judged once.

| `daily_wide` | Sentinel-2, 6 winters | Landsat, 20 winters |
|---|---|---|
| Error removed from the published model | 43.5% [39.2, 48.3], met | 32.0% [10.2, 50.1], met |
| Error removed from round 5 | 17.9% [10.8, 22.8] | 6.4% [-9.7, 19.3] |
| Error removed from NOAA's own forecast | 64.1% [47.0, 72.5] | 52.5% [39.3, 64.8] |
| Snow seen | 9.51% | 3.27% |
| Published model said | 6.41% | 3.94% |
| `daily_wide` said | 8.69%, closer, met | 3.96%, not closer, **missed** |

Resampling whole winters puts the difference between the two distances to Landsat's average at 0.02 points, with a 95% interval of -0.87 to +0.94. The new model is closer in 49% of the resamples. On this condition the two models cannot be told apart, but the condition asked for closer, so it is missed.

The like-for-like satellite-only and no-terrain rivals were not refitted with round 6 settings, so no claim about terrain is made for this model.

On mornings Terra left blank, Sentinel-2 saw snow 51.9% of the time. The published model said 23.9%, round 5 39.7%, `daily_wide` 43.4%.

Landsat has now been used to judge three times. Trying again on the same images until a model lands on the right side of a tie would prove nothing. A further attempt needs images no model has been judged on.
