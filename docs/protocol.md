# Protocol in plain language

Version 1.0.0. The authoritative file is protocol/protocol.json; its SHA-256 appears in every output.

**Question.** Does terrain-aware probabilistic post-processing improve next-day snow-cover prediction over the forecast alone?

**Label.** A site-day is a snow event if at least 5% of valid MOD10A1 pixels in a 3 km buffer show snow, with at least 70% of pixels valid. Cloud is masked, not called snow-free. These thresholds are provisional.

**Forecast.** ECMWF IFS 00 UTC on the previous day, hours D-1 01 UTC to D 06 UTC, through Open-Meteo Single Runs.

**Stages.** Development year 2024 (audit and blocked CV only). Primary: train 2024, test 2025. Model upgrade: train 2024 and 2025, test 2026.

**Decision.** Supported only if the terrain logistic model beats (1) the calibrated raw forecast, (2) weather only, and (3) weather only at unseen sites, each with the 95% interval entirely above zero. Not supported if any interval is entirely below zero. Otherwise inconclusive. Fewer than 30 events means underpowered.

**Uncertainty.** Paired bootstrap over 7-day blocks, all sites together, 2000 draws. Exploratory: a handful of storms per season limits any interval.

**Limits.** 20 sites, MODIS at 500 m, provider-processed forecasts, no ground truth. A supported verdict would be evidence for this setup, not proof of general skill.
