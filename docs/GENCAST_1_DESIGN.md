# GenCast 1: do we beat Google DeepMind's AI ensemble?

29 December 2026. Written and committed before any of these forecasts was downloaded or compared with snow. Jack asked for it. 2025 and 2026 are not read. Nothing is spent.

## What is free

| Forecasts | Winters | Access and licence | Use here |
|---|---|---|---|
| GenCast, WeatherBench 2 | 2020 only | open, CC BY 4.0 | **Cannot decide.** Sentinel-2 saw 28 snowy site-mornings on 9 days that winter (463 on 38 days in 2022), and our model has no NOAA forecast for 2020, so it has no chances to score |
| GenCast, Google's archive (WeatherNext Gen) | 2020 to July 2026 | CC BY 4.0, but needs a Google account on Google's access list, and was marked deprecated on 29 July 2026 | the right data, if it can still be had |
| WeatherNext 2 (called FGN), GenCast's successor, WeatherBench 2 | 2022 only | open, CC BY 4.0 | **used here** |
| GenCast's weights | any | non-commercial, and needs rented GPUs | no |

So this tests us against GenCast's **successor**, in winter 2022. Google reports it better than GenCast on 99.9% of its measures (arXiv 2506.10772). Snowfall is not one of them and they say they have little trust in their rain records, so beating it would suggest, not prove, that we beat GenCast. 2022 was also the winter Google tuned it on, which favours it.

## The rival, made as tough as ECMWF's

Run of 00 UTC the day before, steps 6 to 30, first 32 of 64 members, moved to each site's real height, with height, slope, aspect and season, and our own way of learning. No satellite images. With one winter it cannot teach itself, so it is taught by its closest relatives:

- `ecmwf_taught`: learns from ECMWF's main forecast in every other winter (2016 to 2019, 2021, 2023, 2024). Each member gets a chance and these are averaged.
- `era5_taught`: learns from ERA5, the record Google's model learned from, 2000 to 2019 and 2021, the same way.
- `own_days` (snow on the ground only): learns from ECMWF's ensemble in its other five winters and from the rival's own 2022 outside the ten days scored and seven days either side.
- `ens_taught` (snowfall only): learns from ECMWF's ensemble in its other winters, spread included.

Snow on the ground uses both forms of `docs/ECMWF_RIVAL_DESIGN.md` (trees, and trees averaged with a logistic curve). Snowfall uses the two-step method of Snowfall 2.

Ground for the height correction: ERA5's own, since that is the ground these models learned.

## Ours

As published, with chances saved before today, all taught on 2000 to 2019: `alike` for snow on the ground, Snowfall 2's `version2` for snowfall.

## What counts

- Sentinel-2 leads, then our own record. Landsat is reported.
- Error is Brier. The headline is against **the rival that does best on that judge**, picked after seeing them all.
- Ranges draw whole weeks of the winter, since there is one winter and one storm fills many days.
- **Ahead in 2022** means the range against the best rival is above zero on both Sentinel-2 and our own record.
- **One winter can never settle it.** Whatever comes out, the claim is about winter 2022, not "we beat GenCast".
- Also reported: how the rival does against ECMWF's best version and NOAA with terrain on the same mornings, and our lead without the best week.
- 2022 has been used many times to judge us. This is a comparison, not a blind test.
