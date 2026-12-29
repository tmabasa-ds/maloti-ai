# Round 8: results

Rules, committed first: `docs/ROUND_8_DESIGN.md`. Numbers: `data/practice/round8_live.json`, `round8_afternoon.json`, `round8_choice.json`, `round8_exam.json`. 2025 and 2026 were not read. The winters scored here have been read many times, so nothing here is a blind test. Ranges draw winters and then days within them.

| Question | Answer |
|---|---|
| Can it run without Terra and Aqua? | Nearly as well. On VIIRS alone its error is 2.5% above today's model. **It missed one of the two conditions**: its lead over NOAA and ECMWF averaged together is not clear |
| Does a same-day image help, if NOAA gets its newer run too? | **The lead holds**: 36% [3, 66] less error than NOAA with terrain on Sentinel-2, 48% [35, 60] on our own record |
| Is a neural network better? | **Not accepted.** Clear on 2000 to 2019, too small to tell on 2021 to 2024. `alike` stays the model |
| Does today's model beat both agencies at once? | Yes, 2021 to 2024: 47% [22, 61] on Sentinel-2, 54% [32, 65] on our own record. Landsat 25% [-1, 51], not clear |

## A. VIIRS alone, winters 2023 and 2024

The model learned from Terra and Aqua up to 2022 and had never seen a VIIRS value. Sentinel-2: 5,576 mornings, 486 snowy, on only 38 days.

| Error removed by the VIIRS outlook, against | Sentinel-2 | Our own record |
|---|---|---|
| NOAA with terrain | 26% [6, 50] | 33% [22, 44] |
| Best ECMWF with terrain | 42% [5, 75] | 38% [26, 57] |
| The average of those two | 22% [-4, 56], **not clear** | 29% [18, 43] |
| VIIRS looks and season, no forecast | 62% [41, 83] | 34% [18, 50] |

- Condition 1, clearly ahead of all three rivals without satellites on Sentinel-2: **missed**, because of the third. Condition 2, at most 10% more error than `alike`: met (2.5% more; 14% more on our own record, which is made from Terra and Aqua and so favours a model that sees them).
- Today's model on Terra and Aqua fails condition 1 on these two winters as well (24% [-2, 57]). Two winters are not enough to settle a lead of this size.
- The VIIRS reader finds less snow than the MODIS one: 52% against 69% of Sentinel-2's snowy mornings in 2023, 48% against 53% in 2024. It had one or two winters to learn from, where the other had seven. Its false alarms are as rare (at most 0.5% of bare mornings).
- Any one of the three satellites is nearly enough: error 7% higher on Suomi NPP, 6% on NOAA-21 and 2% on NOAA-20, against all three.

## The afternoon outlook

For files of 2023 and 2024 in NOAA's open archive, 95% of NOAA-20 and NOAA-21 passes were there within 55 minutes, and Suomi NPP within 111. NOAA's 06 UTC run was there by 12:45 South African time on the three days checked. The last pass over the sites is near 14:45, so an outlook at 15:45 can use that day's image (now and then a late Suomi NPP pass would miss it, though the scores include them all) where today's rule waits for one from the day before.

| Error, lower is better | Sentinel-2 | Our own record |
|---|---|---|
| Afternoon outlook (same-day VIIRS, 06 UTC run) | 0.0211 | 0.0160 |
| `alike`, today's model (Terra and Aqua, a day older) | 0.0246 | 0.0183 |
| NOAA with terrain, 06 UTC run | 0.0331 | 0.0307 |

At a chance of 50% or more it was right 91% of the time and caught 77% of snowy mornings; NOAA with terrain was right 84% and caught 62% (Sentinel-2).

**Attacks.**

- Winter by winter on Sentinel-2: 53% [30, 76] in 2024, but 27% [-16, 64] in 2023, not clear alone. On our own record both are clear.
- Without its single best week the lead is 32%, and without its three best weeks 25%. No one storm makes it.
- Scrambling every VIIRS value from the forecast day on changes no input. Scrambling the day before does, as it should.
- The gain over `alike` is not clear: 14% [-12, 39] on Sentinel-2, 12% [-2, 27] on our own record. NOAA's newer run on its own helped its rival by 2 to 3%.
- No claim is made against ECMWF here. Its later run was not tested.

**Rehearsal.** `scripts/data/outlook_run.py` makes one day's outlook from raw files with no MODIS at all. For eight snowy days of 2023 and 2024 it fetched that afternoon's passes, ignored everything later, and finished in 19 to 33 seconds. Its chances match the scored ones closely (correlation 0.986, same side of 50% at 96% of sites); they differ because its readers were taught up to 2022 only. It is not flawless: for 31 May 2023, when Sentinel-2 saw snow at 58 of 68 sites, it called only 29% of sites correctly, and NOAA with terrain 57%.

## B. The network

`storm_alike`, the average of the network and `alike`, had 5.0% [2.2, 7.9] less error than `alike` over 2000 to 2019, and 3.6% [1.0, 6.4] without the four winters its settings were tuned on. The network alone was level with `alike` (0.4% [-5.9, 6.5]), so only the average went on.

One look at 2021 to 2024:

| | Sentinel-2 | Our own record |
|---|---|---|
| Less error than `alike` | 2.6% [-2.0, 6.2], met | 0.8% [-3.0, 4.1], met |
| Average chance (seen 12.25% and 6.89%) | 10.39%, `alike` 10.48%, **missed** | 5.85%, `alike` 5.83%, met |

Three of four conditions met, so it is **not accepted**. The gain was also too small to be sure of. A first run of the choice had one failed fit (a batch of days with no clear morning divided by zero). It was fixed before the choice was made, with no setting changed.

## What this means

Fresher images moved the error far more than a cleverer model did. The next gains are most likely in the VIIRS reader, which has had little to learn from, and in the image's age. A blind test still needs 2025 and 2026.
