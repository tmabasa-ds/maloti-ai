# Blind test on the winters of 2025 and 2026: results

**Passed.** The rules are in `docs/BLIND_TEST.md`. They were written, committed and publicly logged before any snow observation from either winter was read. The test ran once. Nothing was tuned afterwards, and these winters can never be a blind test again.

| Step | Record |
| --- | --- |
| Frozen | commit `0f54d57`, 29 December 2026, 20:53:51 UTC, [public log entry](https://search.sigstore.dev?logIndex=4635523471) |
| Opened | commit `cc7195a`, 20:56:44 UTC, workflow run 52612145606 |
| Result | commit `9710154`, `data/practice/blind_test.json` |
| Model | `models/blind/model.pkl.xz`, SHA-256 `4ed3c549df7f4c6a6514dbeb9606bb33217449ef5eb4b56baf7bd9a4417ab2d3` |

## Score

The share of each rival's error (Brier score) that the model removes, with 95% ranges from redrawing whole weeks. The pass mark is the first two rows in the first two columns: all four ranges had to stay above zero.

| Rival | Sentinel-2 | Our snow record | Landsat (cannot decide) |
| --- | --- | --- | --- |
| **NOAA with the terrain** | **54% [36, 65]** | **65% [55, 73]** | -7% [-90, 32] |
| **Satellites alone** | **38% [25, 50]** | **31% [18, 42]** | 36% [19, 49] |
| ECMWF main forecast with the terrain | 44% [24, 57] | 58% [46, 66] | -4%, unclear |
| ECMWF ensemble with the terrain | 46% [29, 58] | 57% [46, 66] | 13%, unclear |
| NOAA as issued | 76% [62, 84] | 82% [72, 88] | |
| Our model without the terrain | 23% [14, 33] | 9% [2, 16] | |

| | Sentinel-2 | Our snow record | Landsat |
| --- | --- | --- | --- |
| Clear site-mornings | 5,818 | 13,505 | 2,421 |
| With snow | 1,292 on 61 days | 3,601 on 163 days | 93 on 17 days |

On Sentinel-2 the model said 24.5% on average and snow was there 22.2% of the time. When it said 50% or more it was right 84% of the time and found 90% of the snowy mornings. NOAA with the terrain was right 87% of the time and found 49%.

## Fresh snowfall

The snowfall model was 4 to 11% ahead of four versions of ECMWF's forecast on both judges, but every range includes zero. A lead in snowfall is not proven.

## Questions asked afterwards

`scripts/blind/again.py` recomputes the published scores from the committed files and gets the same numbers. It also answers these, which were not part of the test:

- By winter on Sentinel-2, against NOAA with the terrain: 67% [56, 75] in 2025 and 22% [-35, 53] in 2026. The second winter alone does not settle it. Against the main ECMWF forecast: 55% and 24% [-25, 53]. On our own record the lead is clear in each winter.
- Without the model's best three weeks the lead on Sentinel-2 is still clear: 43% [18, 58] against NOAA with the terrain, 30% against the satellites, 31% [7, 45] against ECMWF.
- Both winters were very snowy: 27% of clear mornings on our record.

## Limits

- Two winters, and the lead was smaller in the second.
- Our own snow record comes from the same satellites that feed the model. Sentinel-2 taught the snow reader on earlier winters, but none of its images from 2025 or 2026 did.
- Snow on the ground, not how much falls. Much of the lead comes from the satellite images, which the two agencies' forecasts do not use.
- Landsat had too few snowy mornings to separate the models.
- Terra stopped making new observations on 1 December 2026, so the daily run uses a different satellite, VIIRS, and a separate model. `docs/LIVE_2027_DESIGN.md` tests that one from May 2027.
