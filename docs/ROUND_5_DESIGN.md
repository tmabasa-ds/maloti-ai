# Round 5: how much snow is left, and is it melting

Written and committed before any round 5 model was fitted or scored. Development winters only. The test winters are not read and nothing is locked.

## Where round 4 ended

The snow reader was accepted. On winters it did not see, its label agrees with Sentinel-2 at 0.67 (0.28 for the Terra product's label) and with Landsat, which it never learned from, at 0.59 (0.11).

`maloti_4` was **not** accepted. Against the published model it removed 21% [14, 29] of the error on Sentinel-2 and 15% [-7, 38] on Landsat. The rule needed both intervals above zero, and the average chance to move closer to Landsat's, which it did not (4.8%, against 3.9% for the published model and 3.3% seen). The published model stays for now.

Landsat pictures of the mornings that hurt most were then looked at. Landsat was right: those mornings had thin or no snow left. `maloti_4` had kept its chances near 90% because its look only says "snow or no snow two days ago". A dusting and a deep cover look alike to it, and they do not last alike.

## What changes

1. **Amount.** A second reader, a boosted-tree regression with the same settings and the same winters held back, estimates the share of ground under snow from the same measurements, taught by Sentinel-2's share on clear mornings. The model gets that amount at the last clear reading, its log, and the near sites' amounts.
2. **Melt.** From the forecasts issued since that reading: snowfall, degree-days above freezing at the site's real height, and the amount faded by that warmth with the 5 degree-day scale fixed in round 3.
3. **Trend.** The clear reading before the last one: its amount and its age.

Three candidates, each the equal average of a logistic model and boosted trees with the protocol's settings: `amount` (1), `amount_melt` (1 and 2) and `amount_melt_trend` (all three). A fourth, `amount_melt_trend_deep`, gives the trees more room (500 rounds at a learning rate of 0.03, 31 leaves, at least 200 rows in a leaf).

## Choosing and judging

- **Choice:** the candidate with the lowest Brier error on the repaired label over all 24 held-out winters. Landsat is not looked at to choose.
- **Judging:** that one candidate is then scored on Sentinel-2 and Landsat, with the round 4 rule unchanged. It replaces the published model only if it beats it on both with the 95% interval above zero, and its average chance is closer to how often snow was there on both.
- Rivals get the same new satellite inputs: a satellite-only model with (1), (3) and no forecast, and a model without terrain with (1), (2) at the height of the forecast model's own ground, and (3).

Landsat has now been looked at once, and its pictures suggested this design, so a pass here is weaker evidence than a pass in round 4 would have been. The result is reported either way.
