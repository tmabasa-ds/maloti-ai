# Protocol in plain language

Version 1.2.0. The authoritative file is protocol/protocol.json; its SHA-256 appears in every output.

**Question.** Does terrain-aware probabilistic post-processing improve next-day snow-cover prediction over the forecast alone?

**Label.** A pixel shows snow if its MOD10A1 NDSI snow cover is at least 0.4 (it was any value above 0 in 1.0.0; NASA warns that "not all features with NDSI > 0 are snow"). A site-day is a snow event if at least 5% of valid pixels in a 3 km buffer show snow, with at least 70% of pixels valid. Cloud is masked, not called snow-free. The export also carries the label at NDSI 0.1, and the primary stage is rerun with it as a sensitivity check. Every observation file must state its threshold, and a mismatch stops the run.

**Forecast.** ECMWF IFS control forecast from the 00 UTC run on the previous day, covering D-1 00 UTC to D 06 UTC, from the TIGGE archive (ECMWF Data Store, CC BY 4.0), for every season. TIGGE is 6-hourly: snowfall and precipitation are differences of accumulated fields, the minimum temperature comes from the 6-hour minimum field, means are time-weighted, and snow depth is snow water equivalent at 250 kg/m3. Open-Meteo Single Runs (hourly HRES) is kept as a cross-check for 2024 only.

**Lead times.** The 1 day lead is the primary endpoint. Leads of 2, 3, 4 and 5 days are secondary endpoints: the same window of hours before the target morning, taken from the run issued that many days earlier. Each gets the same models, checks and verdict, reported separately and labelled secondary. Opening a stage scores every lead at once.

**Persistence rival.** A pre-registered rival forecasts snow from the newest clear satellite label acquired before the forecast run day (so at least lead plus 1 days before the target), at most 7 looks back, plus season. The terrain model, and terrain plus persistence, are compared with it by the same interval rule. This is a product check: it does not change the terrain verdict.

**Cloud on storm days.** For every season, the share of clear site-days on forecast storm days (at least 1 cm of forecast snow) versus calm days, and the share of storm site-days with a clear look within 3 days. Storm days come from the forecast, never the label, so this is safe for sealed seasons.

**Successor satellite.** From 2027 the label comes from VIIRS (375 m, VJ110A1 or VNP10A1 version 2) with the same thresholds, but only if, on site-days both sensors saw clearly in 2024 to 2026, the binary labels agree at least 90% of the time and event rates differ by at most 0.05. Otherwise the protocol is amended before 2027 is frozen.

**Stages.** Development seasons 2016 to 2024 (audit and blocked CV only). Primary: train 2016 to 2024, test 2025. Model upgrade: train 2016 to 2025, test 2026. Labels for 2016 to 2023 come from the same MODIS product read through Microsoft Planetary Computer with the Earth Engine rule; on 2024 the two agree on every clear site-day at NDSI 0.4.

**Decision.** Supported only if the terrain logistic model beats (1) the calibrated raw forecast, (2) weather only, and (3) weather only at unseen sites, each with the 95% interval entirely above zero. Not supported if any interval is entirely below zero. Otherwise inconclusive. Fewer than 30 events means underpowered.

**Uncertainty.** Paired bootstrap over 7-day blocks, all sites together, 2000 draws. Exploratory: a handful of storms per season limits any interval.

**Limits.** 20 sites, MODIS at 500 m, provider-processed forecasts, no ground truth. A supported verdict would be evidence for this setup, not proof of general skill.
