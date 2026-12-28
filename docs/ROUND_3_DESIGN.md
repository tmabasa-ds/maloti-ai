# Round 3: a fairer snow rule and short-lived snow

Written and committed before any round 3 score was computed. Development winters only (2000 to 2024, without 2020). The test winters, 2025 and 2026, are not read. This is not the protocol and nothing here is locked.

## What led to this

Round 2 was weaker in 2021 to 2024 than before. To see why, the Terra label was compared with Sentinel-2, which passes at about the same hour and resolves 10 to 20 m (`scripts/data/sentinel2_check.py`). Sentinel-2 was averaged to 500 m cells and given the same rule (NDSI at least 0.4). On 15,629 site-mornings that both satellites saw clearly in 2018, 2019 and 2021 to 2024:

| Terra rule | Share of Sentinel-2 snow mornings it finds | Share of its snow mornings that Sentinel-2 puts under 5% |
|---|---|---|
| NDSI at least 0.4 on 5% of the ground (current label) | 12% | 0% |
| NDSI at least 0.1 on 5% of the ground | 77% | 29% |
| NDSI at least 0.1 on 10% of the ground | 53% | 14% |

- The share found is similar in every winter, so there is no sign that Terra changed between 2018 and 2024. Earlier winters cannot be checked this way.
- Part of the gap comes from MODIS pixels taking in more ground than their nominal 500 m, which blends snow patches with bare ground. The rest is unexplained.
- So the current label means "a large, bright snow cover". It misses most mornings with a smaller but plain snow cover.

These comparisons were seen before this design was written. No forecast had been scored against Sentinel-2.

## The two labels

- `strict`: the current label. Kept so that earlier results stay comparable.
- `wide`: Terra NDSI at least 0.1 on at least 5% of the site's ground. Chosen here because it agrees best with Sentinel-2 of the three rules above (hits divided by hits, misses and false alarms: 0.58, against 0.12 and 0.49).

## What the model gains

`maloti_3` is `maloti` with four groups of inputs added. All of them are known when the forecast is made.

1. `wide_look`: the last clear look measured with the 0.1 threshold as well, with its log and its product with age.
2. `since_look`: from the forecasts issued since that look, the snowfall and the warmth (degree-days above freezing) at the site's real height, the count of days with at least 2 mm of snow, and the look's snow share faded by that warmth with a scale of 5 degree-days. The scale is fixed here, not fitted.
3. `near_look`: the last looks of the other sites, weighted by distance with a 30 km scale and by age with a 3 day scale.
4. `aqua_look`: the last clear look from MODIS Aqua, which passes in the afternoon, with the same two-day delay. Added as a separate model, `maloti_3_aqua`, because Aqua starts in July 2002 and its snow band is partly reconstructed. Winters before 2003 count as no Aqua look.

The model form stays the same: the equal average of a logistic model and boosted trees with the settings already in the protocol.

Rivals: `raw_forecast`, `satellite`, `satellite_weather` and `maloti` as before, and `satellite_3`, which gets every satellite input above (groups 1 and 3) and no forecast. `satellite_3` is the harder rival, because the better looks help it too.

## How it is scored

1. Each winter is held out in turn, on each label. The measure is the share of a rival's Brier error removed, with a 95% interval from resampling whole winters, as in rounds 1 and 2.
2. Main question: does `maloti_3` beat `maloti`? It replaces `maloti` only if that interval lies above zero on the label in use.
3. Second question: does `maloti_3` beat `satellite_3`?
4. Each group is also added to `maloti` alone, to show which one helps.
5. The four recent winters are reported separately whatever they show.

## The referee

Every forecast is then scored against Sentinel-2, which no model is trained on. The event is snow on at least 5% of the site's ground, on mornings Sentinel-2 saw at least 70% of it, whether or not Terra saw it. Winters: 2018, 2019 and 2021 to 2024. Reported for models trained on each label: Brier error, ranking (ROC AUC) and average forecast against how often snow was there. With six winters the intervals will be wide, and that is reported as it is.

All results are reported, including any that go against the model. Because this design was chosen on development winters, only the test winters can confirm it.
