# The cloud fault in other mountain ranges: results

Rules: `docs/CLOUD_FAULT_DESIGN.md`, committed before any data from the ranges was read. Numbers: `data/cloudfault/*.json`. Nothing from 2025 or later was read, and no live model or page was changed.

## Answer

**It does not travel.** None of the three ranges says yes to both questions.

| Range | Is the fault there? | Does it hurt the forecast? |
|---|---|---|
| High Atlas, Morocco | Not there | No |
| Central Zagros, Iran | Not there | Not testable |
| Great Basin, Nevada and Utah | Not there | Not testable |

This is the second scoring. The first also gave no yes, but was void: see below.

## Is the fault there?

How often NASA's maps report anything, on mornings a sharper satellite saw clearly. The Maloti row is the pilot, with the same code.

| Range | Landsat: heavy snow | Landsat: bare | Heavy over bare | Sentinel-2: heavy snow | Sentinel-2: bare | Heavy over bare |
|---|---|---|---|---|---|---|
| Maloti pilot | 4% | 97% | [0.01, 0.07] | 13% | 98% | [0.08, 0.18] |
| Atlas | 78% | 97% | [0.70, 0.87] | 82% | 98% | [0.82, 0.88] |
| Zagros | 85% | 95% | [0.87, 0.95] | 79% | 95% | [0.79, 0.86] |
| Great Basin | 79% | 92% | [0.83, 0.90] | 75% | 95% | [0.75, 0.83] |

The rule said "not there" when both intervals lie above one half. NASA's maps still report heavy snow somewhat less often than bare ground everywhere, but they lose roughly a fifth of those mornings, not nearly all of them as in the Maloti. The same two satellites and the same code showed the fault plainly in the Maloti, so the method can see it where it exists.

Why the Maloti are different was not tested.

## Does it hurt the forecast?

Error removed by putting the blanked mornings back (`full` against `blanked`):

| Range | Landsat, 21 winters | Sentinel-2, 6 winters | Reader against NASA's map, agreement with Sentinel-2 | Verdict |
|---|---|---|---|---|
| Atlas | -0.5% [-1.7, 1.1] | -2.0% [-7.9, 1.4] | 0.83 against 0.75, better | No |
| Zagros | -0.7% [-2.6, 2.6] | -0.4% [-2.1, 2.0] | 0.75 against 0.76, not better | Not testable |
| Great Basin | 3.3% [0.6, 8.1] | 1.2% [-1.1, 5.5] | 0.70 against 0.71, not better | Not testable |

At the Great Basin's snow stations, on every morning under any sky: 0.0% [-0.8, 1.2]. Without the reader check the Zagros would read "no" and the Great Basin "not proven", so the check does not hide a yes.

Ranking, reported but never part of the verdict, moved by about 0.001 or less everywhere.

## Something else that showed, not a finding yet

The forecast taught by the reader had less error than the one taught by NASA's maps, in all three ranges, on both satellites: 40% and 24% in the Atlas, 21% and 19% in the Zagros, 44% and 41% in the Great Basin. **It should not be quoted as a gain.** Nearly all of it comes from how the reader calls snow, not from the blanked mornings. The maps were read with the Maloti's loose rule (NDSI 0.1), which says snow more often than the judges' rule (0.4), so part or all of it may be that mismatch. At the snow stations, which share neither rule, there was no gain: -0.6% [-13.9, 11.6].

## The first scoring

The first run gave "not there" and "no" in all three ranges, but its snow reader was broken by a fault in the Sentinel-2 download. The design file records the evidence and the fix, written before the second run. Its scores are kept in `data/cloudfault/first_run/`. The Landsat scores had been seen by then, so the second run is not a clean first look. Its "is the fault there" answer on Landsat is the same in both, because nothing on that side changed.

## Limits

- Both judges have cloud masks of their own, which can drop snowy mornings NASA also drops. That would hide part of the fault, in the Maloti as well as here.
- Three ranges, picked for dry and mostly treeless ground, are not the world. A fault like the Maloti's may exist elsewhere.
- Snow lies much longer here (20% to 76% of the clear mornings on Landsat, 3% in the Maloti), so a missed morning costs a forecast less.
- Three Landsat scenes and two forecast runs were missing from the archives.
- The design names Sentinel-2 winters 2018 and 2020 to 2023 as the judge. The code also scored 2017, which has teaching images too, so six winters were used in both runs.
