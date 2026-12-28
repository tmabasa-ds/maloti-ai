# Development results: 24 winters on NOAA forecasts

> First scores, on the strict snow rule (NDSI at least 0.4). The main rule and the model have since changed: see `docs/ROUND_3_RESULTS.md`.

28 December 2026. Winters 2000 to 2019 and 2021 to 2024, 97 sites, 261,243 clear site-mornings, 2,818 of them with snow, in 159 separate snow spells. The 2025 and 2026 labels were not read. Full numbers: `data/practice/scores.json`.

Every score is for a winter left out of training. "Error removed" is the share of the rival's Brier error that disappears. Ranges are 95% intervals from resampling whole winters.

| Maloti model against | Error removed | Range | Better in |
|---|---|---|---|
| The season alone | 24.5% | 16.8 to 31.0 | 21 of 24 winters |
| NOAA's own snow fields, calibrated | 24.2% | 16.6 to 30.7 | 20 of 24 |
| The last clear satellite look, no forecast | 7.3% | 3.5 to 11.7 | 19 of 24 |
| The same inputs without terrain | 3.5% | 1.7 to 5.4 | 19 of 24 |

At places the model also never saw (a fifth of the range held out, 15 km buffer): 5.9% (2.3 to 9.9) against the satellite look, 3.0% (1.0 to 5.1) from terrain. Trained on earlier winters only: 6.7% (1.9 to 11.3) and 3.8% (0.7 to 6.3).

When the model says 30 to 50%, snow lay there 41% of the time (average forecast 38%).

## What did not work, and what weakens this

- **The mountain physics did not beat simply adding height, slope and aspect** at known sites (0.3%, range -1.7 to 2.2). It is kept because it also works without a site's history, but that advantage at unseen places is not clear either (1.1%, -1.6 to 4.3).
- **The four recent winters are weaker.** In 2021 to 2024 the gain over the satellite look is 3.9% (-0.3 to 6.3) and terrain adds 1.6% (-6.1 to 5.0). These use NOAA's operational archive, as the sealed winters will. With four winters this could be chance or a real drop.
- **The final model was designed on these winters.** Round 1 had no satellite input; round 2 added it after round 1 showed its value. Two fading snow memories were added after looking at 2016 and 2019 cases, before any scoring. Only the sealed winters can confirm the result.
- NOAA's own snow fields are a weak rival here. The satellite look is the one that matters.
- The satellite look is from two days before the target morning. That it arrives in time in daily use has not been checked. MODIS Terra ended on 1 December 2026, so live use needs VIIRS.
- Winter 2020 is missing: it falls between NOAA's two archives. Three forecast files are absent at NOAA; the two mornings they affect are not scored.
- The label is snow lying on clear mornings, not snowfall.

## Rebuild

    pip install -e .[data]
    for y in $(seq 2000 2019) 2021 2022 2023 2024; do python scripts/data/gefs_season.py --year $y --out gefs/gefs_$y.npz; done
    python scripts/data/practice_run.py --gefs-dir gefs --out data/practice/scores.json

The download is about 5 minutes a winter and the scoring about 10 minutes. Labels come from the `practice-labels` workflow; the site list from `scripts/data/select_sites.py`.
