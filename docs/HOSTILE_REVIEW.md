# Hostile review, 29 December 2026

Jack asked for the work to be judged "almost adversarially". This review was done after the round 7 exam had been read, on the same development winters, so it is a critique of our claims and not a new test. 2025 and 2026 were not read, no model was chosen or changed, and nothing is locked. Code: `src/maloti/review.py`, `scripts/data/review_run.py`. Numbers: `data/practice/main_scores.json`, `review_stand_ins.json`, `review_reports.json`.

Ranges here and on the website now draw winters and then days within each winter. The earlier ranges drew four whole winters and were too narrow. The ranges in `docs/ROUND_7_RESULTS.md` stay as they were set out before that exam.

## Error removed, with the tougher rival first

| Graded on | NOAA plus terrain | NOAA as it comes | Satellites alone | Same model without terrain |
|---|---|---|---|---|
| Exam, Sentinel-2 | 46% [22, 59] | 67% [49, 77] | 43% [19, 67] | 14% [7, 19] |
| Exam, Landsat | 20% [-9, 42] | 55% [31, 73] | 60% [29, 76] | 30% [2, 58] |
| Exam, own snow record | 53% [35, 63] | 73% [59, 81] | 30% [18, 48] | 14% [8, 20] |
| Exam, sites it never saw | 57% [45, 64] | 71% [56, 79] | 25% [12, 42] | 10% [4, 17] |
| All 24 winters, own record | 56% [49, 62] | 76% [70, 81] | 42% [36, 47] | 13% [9, 16] |

Landsat cannot settle the first column. Sentinel-2, our own record and unseen sites can.

## What was wrong, and what was done

| Finding | Done | Still open |
|---|---|---|
| The headline (55%) was against NOAA's forecast at its own smoothed ground height, a weak rival | New rival `noaa_terrain_wide`: NOAA's forecast at the site's real height plus terrain, same trees, no satellites. It leads the website | |
| "Will there be snow tomorrow?" reads as snowfall, where our model is no better than NOAA | The question is now about lying snow, "snowy" is defined beside the headline, and the storm result is on the Results page | A better snowfall model |
| Landsat was the lead judge on 142 snowy site-mornings over 26 days, and drops most snowy mornings as cloud | Sentinel-2 leads (1,454 over 106 days), Landsat second with its limits | |
| Never run on a satellite that will still be flying | Retrained with Aqua alone and with every image a day later: about 19% more error each on Sentinel-2, still 36% ahead of the new rival | Corrected later on 29 December: this said open archives hold only 2026, which was wrong. NOAA's open archive holds 2023 and 2024, and the test has been done (`docs/ROUND_8_RESULTS.md`) |
| "Images no model had been judged on" was untrue of Sentinel-2, and "can't be bent" was premature | Both reworded, and every round is listed with its misses | |
| The draft pass mark was too easy | New rival in the draft, on our own record and on Sentinel-2 | Locking is Jack's decision |
| No one has checked the ground | The snow record set against storms people reported (below) | Dated photos, webcams or station records at our sites |
| Heavy-snow figures left out false alarms | Hits and false alarms shown together | |
| Novelty wording | Explainer matches the search that was done | One abstract (EGU26-20480) unread |

## The snow record against people

For each reported storm in `data/events/snowfall_dates.csv`, does our record show snow at five or more sites within three days? After 28 of 28 storms described as heavy or disruptive, yes. After the 129 other reports, 66%. On any day of the season, 39%. On days since 2013 more than five days from a report, 18%. The rule was set after the record existed, and some logs may lean on satellite pictures, so this is a first check and not proof.

## Attacks that failed

- **Seeing the future.** Scrambling every satellite value from the day before 24 June 2022 onward, and every later forecast, changed no input for that morning and no training input.
- **Repeating the last picture.** When the last look showed no snow, the model still caught 67% of the snowy mornings at 50% or more, and was right 86% of the time (Sentinel-2).
- **A satellite rival starved of terrain.** With height, slope and aspect added, that rival still has 42% of its error removed on Sentinel-2 and 58% on Landsat.
