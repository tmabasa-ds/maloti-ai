# What a phone tells people about Maloti snow: results

1 January 2027. Rules: [PHONE_FORECAST_DESIGN.md](PHONE_FORECAST_DESIGN.md), committed first. Code: `scripts/data/phone_forecast.py`. Numbers: `data/practice/phone_forecast.json`.

**The plain forecast rarely misses fresh snow. It cries snow too often: fewer than half of its snow calls left fresh snow that a satellite could see.**

## Winters 2025 and 2026, one day ahead
Forecast says snow = 1 mm of water or more as snow, on any day between two clear looks. No fitting to past snow.

| | Sentinel-2, 356 snowfalls: found | Calls that were right | False alarms | Own record, 484 snowfalls: found | Calls that were right | False alarms |
|---|---|---|---|---|---|---|
| ECMWF, as it comes (behind Yr) | 92% | 47% | 372 | 82% | 58% | 289 |
| ECMWF, temperature at the real height | 99% | 38% | 581 | 89% | 45% | 525 |
| NOAA ensemble mean, as it comes | 86% | 57% | 227 | 71% | 67% | 171 |
| NOAA ensemble mean, real height | 99% | 46% | 417 | 88% | 57% | 319 |
| **Ours, at 50% or more** | 81% | 90% | 32 | 73% | 91% | 36 |

- **At 50% ours finds less than ECMWF as it comes.** It is more careful, not better at everything.
- **Loosened until it finds the same number** as ECMWF as it comes, ours makes 77 false alarms against 372 on Sentinel-2, 79% [58, 93] fewer, and 80 against 289 on our own record, 72% [52, 93] fewer.
  This comparison was added after the first scores were seen.
- **Big calls are better.** When ECMWF as it comes gives 10 mm or more (about 10 cm), fresh snow was seen 74% of the time on Sentinel-2 and 88% on our own record.
- **2021 to 2024 look the same or worse**, Sentinel-2, 567 snowfalls: ECMWF as it comes found 83% and was right 32% of the time, NOAA 79% and 42%.
- **Snow already lying.** On 1,298 mornings with snow on the ground, the forecast for that day mentioned new snow on 6 to 11%. A weather forecast is not meant to report lying snow.

## Limits
- **A false alarm here can be snow that fell and melted** before the next clear look. Our model was taught to predict snow that lasts until then, and the plain forecast was not. That favours ours.
- Rebuilt from the same models, not read off the apps. Apps add their own processing and may use a later run. NOAA's ensemble mean stands in for GFS.
- Yr corrects temperature for height. Whether its snow symbol follows is not documented, so both heights are shown.
- The South African and Lesotho weather services' own forecasts, and Snow Report's, are **not** scored here. Nobody appears to have published their accuracy for Maloti snow.
- 22 days with snowfall on Sentinel-2 and 53 on our own record. These winters had been used before, so this is not a blind test. One day ahead only.

## Who sees which forecast
- Yr's global forecast is [ECMWF's main model](https://docs.api.met.no/doc/locationforecast/FAQ). Similarweb ranked Yr [first among weather apps on Android](https://www.similarweb.com/top-apps/google/south-africa/weather/) and
  [third on iPhone](https://www.similarweb.com/top-apps/apple/south-africa/weather/top-free/) in South Africa in late December 2026. Ranks are not user counts.
- snow-forecast.com uses [NOAA's GFS](https://www.snow-forecast.com/pages/faq). Google names [ECMWF, NOAA and its own WeatherNext](https://support.google.com/websearch/answer/13687874) among its sources, and no southern African service.
- The South African Weather Service runs the [UK Met Office's model at 4.4 and 1.5 km](https://scielo.org.za/pdf/sajs/v117n9-10/18.pdf). Lesotho is in a WMO programme that shares
  [ECMWF, NOAA and other forecasts](https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/severe-weather-forecasting-programme-swfp/swfp-southern-africa) with its weather service.
- In Lesotho [59% get news from radio at least a few times a week, 20% from the internet; 53% and 11% in rural areas](https://www.afrobarometer.org/wp-content/uploads/2025/09/AD1051-Basotho-support-medias-watchdog-role-but-doubt-their-media-is-free-Afrobarometer-24sept25.pdf) (Afrobarometer, 2024).

## The apps that come on the phone
| App | Share of phones, South Africa / Lesotho | Fed by |
|---|---|---|
| Samsung Weather | [50%](https://gs.statcounter.com/vendor-market-share/mobile/south-africa) / [62%](https://gs.statcounter.com/vendor-market-share/mobile/lesotho) | [The Weather Channel](https://news.samsung.com/global/samsung-galaxy-note10-users-get-new-and-upgraded-weather-data), everywhere but China, Japan and Korea (Samsung, 2019; no newer statement found) |
| Apple Weather | 19% / 8% | Apple's own mix of [NOAA, ECMWF, UK, German, French, Canadian and Japanese models](https://developer.apple.com/weatherkit/data-source-attribution/) |
| Google (Search, Android, Pixel) | not known | Google's own system, [WeatherNext a main source](https://support.google.com/websearch/answer/13687874), with ECMWF, NOAA and others |
| Honor, Huawei, Xiaomi | 9%, 7%, 4% / Huawei 7%, Xiaomi 5% | Not confirmed. [AccuWeather supplied Honor](https://www.accuweather.com/en/press/62810049) in 2017 |

Shares are StatCounter's, December 2026, from web use. No app names a South African or Lesotho weather service as its source of daily forecasts here.

**Google's model against ours, winters 2022 to 2024, one day ahead.** The raw WeatherNext 2, not Google's app. Each winter by a version of ours that did not learn from it.

| | Sentinel-2, 388 snowfalls: found | Right | False alarms | Own record, 490: found | Right | False alarms |
|---|---|---|---|---|---|---|
| WeatherNext 2, as it comes | 87% | 28% | 853 | 82% | 30% | 942 |
| ECMWF, as it comes | 76% | 29% | 715 | 70% | 30% | 796 |
| NOAA ensemble mean, as it comes | 70% | 37% | 460 | 56% | 34% | 521 |
| **Ours, at 50% or more** | 53% | 81% | 49 | 43% | 82% | 47 |

Loosened to find as many as WeatherNext 2, ours makes 69% [57, 81] fewer false alarms on Sentinel-2 and 53% [37, 66] fewer on our own record. At 50% ours misses about half of the snowfalls in these winters.
The middle member in place of the mean gives nearly the same (84% found, 30% right). These winters helped choose our model, which flatters it.

**Apple's and Samsung's forecasts cannot be scored.** No past forecasts of theirs for the Maloti were found in the open. ForecastWatch sells archives that include Africa, with no price shown and no word on Lesotho.

**Recording them from May**
- **Apple WeatherKit**: inside the developer membership, 500,000 calls a month. Its agreement is [quoted](https://github.com/roznet/connectstats/pull/185) as forbidding storage. The agreement itself was not read.
- **Google Weather API**: about 10,000 calls a month free. [Forecasts must be deleted](https://cloud.google.com/maps-platform/terms/maps-service-terms) after 1 hour (hourly) or 24 hours (daily).
- **The Weather Company**: [$500 a month](https://www.weathercompany.com/weather-data-apis/weather-data-apis-packages-pricing/) on a yearly term. The 30-day trial is for registered businesses. Storage terms not found.
- **AccuWeather**: [no archive, and no rating of its service](https://developer.accuweather.com/documentation/terms-of-use).

None clearly allows a record without permission. Google's WeatherNext model itself is kept by Google and open (CC BY 4.0) once the hours it forecasts are an hour past, so it can be read after the season.
