# What people here are told: a daily record, winter 2027

A draft until 1 May 2027. Asked by Jack on 1 January 2027: is there a real gap between the snow forecasts South Africans and Basotho get and what then happens? `docs/PHONE_FORECAST_RESULTS.md`
answers it for forecasts rebuilt from ECMWF and NOAA. This records what was really published.

**It is separate from the live 2027 run.** It has its own workflow (`told.yml`), script (`scripts/told/record.py`) and branch (`told`). It changes none of that run's rules, files or verdict, and that run never reads it.

## What is recorded, 30 April to 29 September 2027, for the mornings of 1 May to 30 September

| Source | What | Why it may be kept |
|---|---|---|
| Yr (MET Norway) | The next 78 hours at the 97 sites: temperature, rain or snow amount, chance, weather symbol. Once a day, from 12 UTC | [CC BY 4.0](https://docs.api.met.no/doc/TermsOfService), with credit. The service asks every client to name itself |
| South African Weather Service | Its feed of official warnings, and each warning | The feed is marked "Public Domain" |
| Lesotho Meteorological Services | Its feed of official warnings, and each warning | The feed is marked "public domain" |

**Google's WeatherNext needs no daily recording.** Google keeps every run with its start time, and its [terms](https://storage.googleapis.com/weathernext-public/terms-of-use.pdf) put any data about a time
more than an hour past under CC BY 4.0. So the winter is read from Google's archive afterwards, by the rule below, and the live terms never apply. It needs the access Jack already has, and no new account or secret.
If Google announces that the archive will close, it is copied before then. The reader is not written yet: it cannot be tried without that access.

Warnings are not daily forecasts. A quiet day in a feed means no warning was published there, not that no snow was forecast.
On 1 January 2027 the Lesotho feed was empty and had last changed on 29 July 2026, so it may hold little even when snow comes.

## Not recorded, because permission would be needed or the terms were not found
- **Snow Report**: no downloading or reposting, and other channels must ask first.
- **snow-forecast.com** and **mountain-forecast.com**: no copying of any part of the site. snow-forecast.com allows extracts for a person's own reference only.
- **The daily public forecasts of both weather services**, on their websites, radio, TV and social media: no terms that allow copying were found.
- **Apple, Google's Weather API, The Weather Company (Samsung) and AccuWeather**: none clearly allows keeping its forecasts, see docs/PHONE_FORECAST_RESULTS.md. If Apple or The Weather Company
  gives written permission before 1 May 2027, it is added here with the words of the permission.

## How it will be scored, after the season
- Same judges and windows as docs/PHONE_FORECAST_DESIGN.md: bare at one clear look, fresh snow or none at the next. Sentinel-2 first.
- **Yr says snow** for a day if any period in the 24 hours ending at 06 UTC has a symbol with snow or sleet in it, and those periods add up to 1 mm of water or more. Also shown: any snow symbol at all.
  Read from the record made the day before.
- **WeatherNext says snow** by the same rule, from the run started at 06 UTC the day before (out by about 14 UTC), newest version in operation on 1 May 2027: mean of its members, 1 mm of water or more as snow
  in those 24 hours, temperature at the model's own ground as in docs/PHONE_FORECAST_DESIGN.md. It is the model behind Google's weather, not what Google's app shows.
- Our chances are the ones already published by the live run, yes at 50% or more, and also loosened or tightened to find as many snowfalls as Yr.
- **Warnings** are only described: for each storm, whether one for snow was out beforehand, how long before, and for which area. There will be too few to score.
- A missing day counts for nobody.
- A light fall that melts before the next clear look counts as a false alarm, which favours ours. Say so with every result.

## Changes before 1 May 2027
None yet.
