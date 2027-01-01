# The live winter of 2027

Written and committed on 29 December 2026, before the live run had made a single chance. Jack asked for it that day. The rules are a draft until 1 May 2027, the first scored day, and may change before then, with every change listed at the end. From that day they stay as they are. The winters 2025 and 2026 are not read, and this run does not open them.

## What it is

Every afternoon from 1 May to 30 September 2027, chances for the next morning at the 97 sites, made from files anyone can download, published and time-stamped before the morning comes. ECMWF's and NOAA's forecasts for the same morning are published in the same file. Whatever the winter brings, nobody can say the chances were tuned afterwards.

Until 30 April 2027 it runs as a rehearsal, on days from 15 December 2026. Rehearsal days find faults. They are never scored as evidence.

## What each day's file says

For the morning of day D, made on the afternoon of the day before:

**Snow on the ground at D** (`cover`)

| Name | What it sees |
|---|---|
| `maloti` | Our model: VIIRS images up to that same afternoon, NOAA's forecast, the terrain |
| `noaa` | NOAA's ensemble taught the terrain with our own learning, no satellites |
| `ecmwf` | ECMWF's main forecast, taught the same way, trees and a logistic curve averaged |
| `ecmwf_ens` | The first five members of ECMWF's ensemble, taught the same way. The strongest ECMWF version in 2023 and 2024 |
| `both` | The average of `noaa` and `ecmwf_ens` |
| `satellite` | VIIRS alone, no forecast |

**Fresh snow** (`fell`), the chance that snow falls in the day that ends at 06 UTC on D

| Name | What it sees |
|---|---|
| `maloti` | Snowfall 3: a NOAA part and an ECMWF part, averaged as odds, with the air above the mountains and a say for every site (docs/SNOWFALL_3_DESIGN.md) |
| `version2` | Snowfall 2, our model until 29 December 2026 (docs/SNOWFALL_2_DESIGN.md) |
| `ecmwf_own`, `ecmwf_ens_own` | ECMWF, learning from its own past winters |
| `ecmwf_taught`, `ecmwf_ens_taught` | ECMWF given the whole method of version 2, NOAA's winters included |
| `ecmwf3`, `ecmwf_ens3` | ECMWF given the whole method of version 3. The first is also a part of our own model. The ensemble uses the main forecast's upper air |
| `noaa` | The NOAA part of version 2 alone |

The file also holds, per site, the snow each agency forecasts as it comes, the forecast warmth, the forecast runs and satellite passes used, the fingerprint of the model file, and the code version.

## Same information for everyone

- Everyone gets the newest run that is out: 06 UTC of the day before, for NOAA (out by about 10:00 UTC), ECMWF's main forecast (12:30) and its ensemble (13:05). The first six hours come from the 00 UTC run, as in docs/ROUND_8_DESIGN.md.
- If any of the three 06 UTC runs is missing, all of them use 00 UTC.
- Only our model and `satellite` see images. That is the point of the comparison, and it must be said each time: a lead on snow cover comes mostly from satellites that ECMWF's forecast of the surface does not use here. It is not a better weather forecast.
- Suomi NPP stopped on 2 November 2026. NOAA-20 and NOAA-21 remain. The scores for 2023 and 2024 used three satellites, so the result with these two is worked out and published before the first live day.

## Proof of time

1. The file is made by a public GitHub Actions run, from public code.
2. In that run its fingerprint goes into Sigstore's public log through GitHub's artifact attestations. We cannot backdate or remove an entry. Anyone can check a file with `gh attestation verify <file> --repo tmabasa-ds/maloti-ai`.
3. The file is then committed to the branch `live`.

**Deadline: 20:00 UTC (22:00 in South Africa) on the day before D.** The log's time decides, not ours. A day without a logged file by then counts for no one: it is left out for every model and listed as missed. A published file is never replaced. If one turns out wrong, the fault is written down beside it.

The daily period for fresh snow has partly passed when the file is made, for every model alike. Snow on the ground at D has not been seen by anyone then.

## The model

Snow on the ground and the older snowfall model are in `models/live/`, Snowfall 3 in `models/live/snowfall3/`. Taught on all development winters, 2000 to 2024 without 2020, with nothing chosen again. The files are fingerprinted, and each day's file names them. From 1 May 2027 they do not change. An improved model may run beside it under another name. It cannot take its place in this test.

## Judges

- **Sentinel-2** leads: snow on 5% or more of the clear ground, clear ground on 70% or more, exactly as before (`scripts/data/sentinel2_check.py`).
- **Our own record** second: what the VIIRS reader makes of day D itself. It uses the same satellites as our model, so it cannot carry a claim alone.
- Landsat is reported if it can be read, and decides nothing.
- For fresh snow: pairs of clear looks, bare and then clearly snowier, at most 10 days apart on Sentinel-2 and 7 on our record. The chance of a window comes from the published daily numbers and the second step's fixed numbers, which are published with the model.

Any station or photograph that becomes available is added as a further judge, and named before it is compared.

## What decides

Error is the Brier score. Ranges are 95%, drawing days, and again drawing whole weeks. The wider one counts.

**We say "better than ECMWF at snow on the ground this winter" only if** `maloti` has clearly less error than `ecmwf` and than `ecmwf_ens`, on Sentinel-2 and on our own record, and its average chance is between 0.8 and 1.25 times what was seen on Sentinel-2.

**We say "better than ECMWF at snowfall this winter" only if** the same holds for `fell` against all six ECMWF versions.

Beating `noaa`, `both` and `satellite` is judged in the same way and reported as its own line. If `maloti` does not clearly beat `both`, that is said wherever a win over ECMWF is.

At least 100 snowy site-mornings on 10 days (Sentinel-2), or 100 snowfalls on 8 closing days, or the answer is "cannot decide". If more than a tenth of the days are missed, that is said beside every result.

One winter is one winter. A win is written with the year in it.

## How likely is a clear answer

Read from winters already used, so only a guide.

- Snow on the ground, chances made without that winter: against the toughest ECMWF version on Sentinel-2, 2024 alone would have been a clear win (75%, 47 to 87) and 2023 alone would not (31%, -16 to 64). On our own record both would have been. **About an even chance.**
- Fresh snow: in none of 2021 to 2024 would one winter alone have shown a clear win over all four versions. **A clear win on snowfall in one winter is unlikely.** The run goes on in 2028 with the same rules, and the two winters together are then read once.

Scores are shown as they grow during the winter, marked as unfinished. The verdict is read once, after 30 September 2027.

## What can go wrong

- **ECMWF's cycle 50r2** changes file formats, perhaps during the winter (no date yet; test phases in the first half of 2027). Rain changes from metres to kg per square metre. The reader checks the unit in each file and stops on anything it does not know.
- **NOAA's next ensemble** has no date. If it comes mid-winter, the change is noted and the run goes on.
- **GitHub starts jobs late** or skips them. On 29 December 2026 every start came after the deadline, and on 31 December two of fourteen hourly starts had come by 21:00 UTC. So there are two an hour from 00:17 UTC, and any one that begins between 08:30 and 19:40 UTC makes the day. One that begins before 14:05 UTC waits until the files are out. A second clock outside GitHub can start the run (`web/api/start-live.js`) once its key is set.
- **The public log fails.** The run tries twice. If both fail, the day's file is not published, and a later start makes it again.
- **An old file or image can no longer be read.** After 17:00 UTC the run goes on without that day in its history, says so in the day's file (`history_gaps`), and never lets it stop later days.
- **The upper air cannot be read.** The run waits for it like any other file. If it is still missing at 17:00 UTC, Snowfall 2 stands in for that day, for our model and for the two ECMWF versions made with version 3's method, and the day's file says so.
- **A satellite fails.** The run goes on with the other. With none, it uses the last images it has, and says so.

This is research. It gives chances for study sites, not warnings, and no advice about travel or safety.

## The two satellites on 2023 and 2024

Promised above, and done on 29 December 2026 before the first live day. `scripts/live/replay.py` ran 302 afternoons through the code of the live run, with models that had learned nothing after 2022, a snow reader that had not seen the winter in question, and only NOAA-20 and NOAA-21. Numbers in `data/practice/live_replay.json`.

Snow on the ground on Sentinel-2, 5,576 clear site-mornings, 486 of them snowy, on only 38 days. Error 0.0213 (0.0209 with three satellites). Average chance 0.90 of what was seen.

| Against | Error removed | 95% range |
|---|---|---|
| NOAA with terrain | 36% | 4 to 66 |
| ECMWF's main forecast with terrain | 50% | 33 to 77 |
| ECMWF's ensemble with terrain | 56% | 19 to 86 |
| NOAA and ECMWF averaged | 37% | 5 to 72 |
| Satellites alone | 55% | 21 to 86 |

Limits: both winters had been used before. ECMWF had only its 00 UTC run here, since the 06 UTC run is not in our archive, so no claim against ECMWF rests on this table. Fresh snow: 13 to 16% less error than ECMWF's main forecast and 15 to 21% less than its ensemble, but only one of the four ranges is above zero, so not clear.

## Changes before 1 May 2027

- 29 December 2026: the model file is kept in `models/live/` on the main branch, not beside the results. Its content and the rules are the same.
- 29 December 2026: summer days show chances near 1%, with a few higher. The models learned from May to September only, so rehearsal chances outside those months mean little. The website says so.
- 29 December 2026: the run waits until 17:00 UTC for late files, not 15:15. On the first day ECMWF's 06 UTC ensemble reached the open store at 13:45 UTC, 40 minutes later than the time noted above. Waiting longer means the fallback to the 00 UTC runs is used less often. The deadline is the same.
- 30 December 2026: fresh snow now comes from Snowfall 3 (docs/SNOWFALL_3_RESULTS.md), from the file for 31 December on. Snowfall 2 is still published each day as `version2`. ECMWF given version 3's method joins the rivals, so a win on snowfall now needs six ECMWF versions beaten and not four, which makes it harder. The run also fetches temperature, moisture and wind at 850, 700 and 500 hPa from NOAA's control run and ECMWF's main forecast, 06 UTC laid over 00 UTC as for the rest. The model learned from 00 UTC runs only.
- 30 December 2026: GitHub began the first scheduled starts too late for the deadline, so they are now spread from 05:17 UTC and wait for the files. What is made, from which files, and the deadline are the same.
- 1 January 2027: protection against losing a day. More scheduled starts, waiting from 08:30 UTC, and an optional second clock. A file that cannot be logged is not published. A 06 UTC file that cannot be read counts as missing, an old run that cannot be read is left out of the history, and a satellite that cannot be read is left out, each only after waiting as before. Files are written whole or not at all. Where every input is there, the chances are the same: the file for 1 January 2027 was remade from the stored inputs and matched.
- 1 January 2027: a file made from exactly two days of forecasts could not be made (the ECMWF features of three days before came out a row too long). That would have struck the files for 2 January and 2 May 2027. Fixed. Chances from any other number of days are the same.
