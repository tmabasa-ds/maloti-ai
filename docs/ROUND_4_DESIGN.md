# Round 4: the snow hidden under the cloud mask

Written and committed before any round 4 model was fitted or scored. Development winters only (2000 to 2024, without 2020). The test winters, 2025 and 2026, are not read. This is not the protocol and nothing here is locked.

## What led to this

The published model says snow 6.4% of the time on mornings Sentinel-2 sees clearly, and Sentinel-2 finds it 9.5% of the time. Splitting those 17,575 mornings showed where the gap comes from:

| Mornings Sentinel-2 saw clearly | Site-mornings | Model said | Sentinel-2 saw snow |
|---|---|---|---|
| Terra also gave a label | 15,629 | 4.2% | 4.2% |
| Terra called it cloudy | 1,946 | 23.9% | 51.9% |

On the 582 site-mornings with snow on more than half the ground, Terra gave a label on 3. A random 24 of them were looked at in true colour and shortwave infrared: all 24 show snow on the ground under a clear sky. The Terra product's cloud mask takes bright, widespread snow for cloud. A study of snow in Lesotho reported the same fault and built its own snow map for that reason (Wunderle, Gross and Hüsler 2016, Remote Sensing 8, 448).

So the training label leaves out most of the heaviest snow, the model's own satellite looks do too, and the published scores are computed without those mornings.

These comparisons were seen before this design was written. No repaired label and no new model had been made.

## Step 1: read the snow again

`raw_terra` and `raw_aqua` hold summaries of the raw NDSI over every pixel of a site, including those blanked as cloud (`scripts/data/modis_raw_ndsi.py`).

The snow reader is a boosted-tree classifier with the settings already in the protocol. It sorts each site-morning into three groups: cloudy, clear without snow, clear with snow. Its inputs are the raw summaries and the product's own values from Terra and Aqua of the same day, and nothing else: no forecast, no terrain, no date, no neighbouring site. The forecast model can therefore not leak into its own label.

It learns from Sentinel-2. A morning is "clear" when Sentinel-2 saw at least 70% of the ground and "snow" when at least 5% of the ground was snow, as in round 3. For any winter from 2018 on, the reader used is one that never saw that winter.

The repaired label: missing when the chance of cloud is 0.5 or more; otherwise snow when snow is at least as likely as no snow.

The reader is accepted only if, on winters it did not see, its label agrees better with Sentinel-2 than the current label does. The measure is hits divided by hits, misses and false alarms, over all mornings Sentinel-2 saw clearly, where a morning left without a label counts as a miss if there was snow.

## Step 2: retrain

`maloti_4` has the inputs and form of `maloti_3_aqua`, with the repaired reading in two places: as the label, and as extra looks (the last clear morning's reader chance of snow, its age, and the same for near sites). The round 3 look inputs stay. When a winter from 2018 on is scored, every label and look in training and scoring comes from readers that never saw that winter.

Rivals get the same label and the same looks: `raw_forecast`, `satellite_4` (no forecast) and `no_terrain_4` (weather at the height of the forecast model's own ground).

The cheap alternative is also tried: `maloti_3_shifted`, the published model with its chances corrected by a two-number logistic curve fitted to Sentinel-2 on the other winters. If that does as well, the simple fix wins.

## Step 3: the judges

1. **Sentinel-2**, 2018, 2019 and 2021 to 2024, each winter unseen by the reader and by the model.
2. **Landsat 5, 7 and 8**, winters 2000 to 2019 without exception for sensor (`scripts/data/landsat_check.py`). No reader and no model is trained on it, so it is the independent judge. It has the same 500 m cells, NDSI rule, 5% and 70% as Sentinel-2.

Reported on both: Brier error, ranking, average chance against how often snow was there, and the same split into mornings with and without a Terra label.

`maloti_4` replaces the published model only if, on **both** judges, it removes error from it with a 95% interval (whole winters resampled) above zero, and its average chance is closer to how often snow was there. If only one judge agrees, that is reported and the published model stays.

The four recent winters are reported separately whatever they show. All results are reported, including any against the model. Because this design was chosen on development winters, only the test winters can confirm it.

## Known limits

- Sentinel-2 and Landsat have cloud masks of their own, which can also take snow for cloud. That would make snow look rarer than it is, not more common.
- Sentinel-2 was an outside judge in round 3. It now teaches the reader, so it is a held-out-winter judge, no longer a fully independent one. Landsat takes that role.
- Landsat passes every 8 to 16 days, and Landsat 7 has gaps after May 2003.
