# Snowfall 2: results

Rules, committed first: `docs/SNOWFALL_2_DESIGN.md`. Numbers: `data/practice/snowfall2.json`. The winters 2025 and 2026 were not read. The live site was not changed.

**Version 2 is a much better model on the winters we already had, but a win over ECMWF is not proven.** On 2021 to 2024 it is ahead of ECMWF's forecast given the same method by 14% on Sentinel-2 and 8% on our own record, and only the first is clear. On the fresh months, April and October, there was too little snow to decide, and it was not ahead. For dustings it is a tie.

## Exam A, the one that counts: April and October, never seen before

35 snowfalls on 9 closing days in 4,350 windows. The rules asked for at least 100 snowfalls, so the exam **cannot decide**. What it showed all the same:

| Version 2 against | Less error | Years better |
|---|---|---|
| ECMWF main forecast, own winters (the best rival) | **-2%** [-39, 17] | 3 of 7 |
| ECMWF ensemble, own winters | +5% [-65, 23] | 3 of 6 |
| ECMWF main forecast, taught with NOAA's winters | +16% [-3, 37] | 6 of 7 |
| ECMWF ensemble, taught with NOAA's winters | +35% [17, 58] | 6 of 6 |

- **The level was missed.** It expected 59 snowfalls and 35 were seen, 1.67 times too many. The level had been a worry in the other direction. The ECMWF versions also expected too many (40 to 67).
- So version 2 should not be used in April or October.
- It was a weak plan: the number of snowfalls could have been guessed as small beforehand.

## Exam B: 2021 to 2024, May to September, used before

Version 2 learned from 2000 to 2019. The rivals learned from every other winter, 2021 to 2024 included.

| Version 2 against | Sentinel-2 (567 snowfalls) | Own record (647) |
|---|---|---|
| ECMWF main forecast, taught with NOAA's winters (best rival) | **14%** [2, 31], 4 of 4 | 8% [-4, 21], 3 of 4 |
| ECMWF main forecast, own winters | 14% [5, 25] | 12% [0, 26] |
| ECMWF ensemble, own winters | 14% [-3, 34] | 16% [-2, 36] |
| ECMWF ensemble, taught with NOAA's winters | 16% [-2, 41] | 13% [-4, 34] |
| NOAA part alone | 2% [-9, 10] | 6% [-1, 12] |

The level is inside the allowed range: 0.92 on Sentinel-2 and 0.85 on our own record, against 0.75 for version 1 on our own record. When it gives a window 50% or more, snow was seen 77 to 79% of the time, and it catches about half of all snowfalls (52 and 46%).

## Trying to break it

Done after the scores, so these take away and do not add.

- **ECMWF averaged with itself.** Averaging helps any forecast, and ours is an average of two. Against the average of all four ECMWF versions the lead on Sentinel-2 is 12% [0, 31], with the lower end just below zero, and on our own record 9% [-4, 26].
- **A few storms carry it.** Without the closing day that helped most, the Sentinel-2 lead over the best rival is 10% [1, 22]. Without the best three it is 7% [-3, 16]. That is a harsh test, but it says the lead rests on few storms.
- **Joining ECMWF to NOAA adds little there.** The gain over our NOAA part alone is not clear on either judge.
- **Version 2 against version 1** on the same windows: 21% [4, 31] less error on Sentinel-2, 12% [-5, 25] on our own record. Against the ECMWF rivals of `docs/ECMWF_RIVAL_RESULTS.md` it is 27 to 29% and 19 to 22%, all clear. **These numbers flatter it and must not be quoted as a win over ECMWF:** version 2 is told how warm it was forecast to be between the snowfall and the closing look, and those older models were not. Given the same step, ECMWF's error falls almost as much.

## Exam C: dustings on reported dates

36 of 439 days in April and October carry a report. Version 2 had 0.6% [-8, 8] less error than ECMWF's main forecast and 4.8% [-3, 12] less than its ensemble. **A tie**, as expected. Its highest tenth of days held 58% of the reported days, ECMWF's main forecast 53%.

## What was learned

- Separating "did it fall" from "did it last" is the largest improvement found so far in the snowfall work, and it helps every forecast, ECMWF's too.
- With that done, whose weather model is used matters little here. Three independent tries now say the same: the next gain has to come from more storms or a better record of them, not from another forecast.
- To settle whether we beat ECMWF at snowfall, more ECMWF winters are needed. Its forecasts for 2007 to 2015 are in the TIGGE archive, on winters where our record of snow already exists and ECMWF has never been compared. That would more than double the winters.

## What may be claimed

- Yes: "Our second snowfall model makes about 8 to 14% less error than ECMWF's forecast given the same method, on four winters used before. This is not yet proven: on fresh months there was too little snow to tell."
- No: "we beat ECMWF at snowfall", any of the 19 to 29% figures, or any claim about dustings, April or October.

## Next: ECMWF's winters 2007 to 2015

`scripts/data/ecmwf_earlier.py` asks the TIGGE archive for them, 47 small requests, ahead of the 2016 to 2024 requests in the `dev-run` job. Nothing downloaded or queued is dropped. The queue has been letting about one to three requests through a day, so expect two to six weeks. The rules for scoring those winters will be written before any of them is compared with snow. They helped choose the NOAA part of version 2, so they are new for ECMWF, not for the model.
