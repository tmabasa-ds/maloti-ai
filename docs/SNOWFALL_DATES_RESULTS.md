# The snowfall forecast against reported dates

Rules, committed before the search: `docs/SNOWFALL_DATES_DESIGN.md`. The list, committed before any chance was read: `data/events/snowfall_dates.csv` (299 rows, 287 without the satellite-only ones). Numbers: `data/practice/snowfall1_dates.json`. 2025 and 2026 are not on the list. The model was not changed.

**The forecast did not reach the mark written beforehand.** 38% of reported storms fell among its highest 5% of days; 80% was expected. It carries real information about when snow falls, but on these dates it is no better than NOAA's own snowfall.

## The list

131 storms from 2000 to 2024, built from the yearly snow logs of the hikers' forum Vertical Endeavour, the Lesotho snowfall days in Marinaki and Fitchett (2024), the histories kept by Snow Report SA and southafricanresearcher.com, and news reports. 111 of the 131 are from 2013 on, when full logs exist. One, at Elliot, has no study site within 60 km.

## Found among the highest days (130 storms)

| | Highest 2% | Highest 5% | Highest 10% |
|---|---|---|---|
| Snowfall model | 23% | **38%** | 55% |
| NOAA's snowfall | 23% | 37% | 57% |
| Height correction only | 23% | 41% | 62% |
| Time of year and height | 2% | 5% | 10% |
| Random dates | 3% | 7% | 14% |

- Model minus NOAA at 5%: +0.8 points [-5.4, +6.9]. No difference can be shown.
- Model minus the simple height correction: -3.1 points [-7.7, +0.8] at 5%, and **-6.9 [-12.3, -2.3] at 10%. There the simple correction is better.**
- 2000 to 2012, mostly storms large enough for the news: 85% of 20 found at 5%. 2013 to 2019: 30% of 71. 2021 to 2024: 28% of 39.

## Days called

In the 11 winters with a full log, 160 of 1,672 days have a report. Of the model's 160 highest days, 77% fall on a reported day or beside one (NOAA 74%, height correction 78%, chance 22%). Of its 80 highest, 86% do. So a high chance is usually followed by a real report. This is the first check of false alarms, and it is a kind one, because a day either side counts.

## Why so many were missed

Worked out after scoring, so these explain and do not excuse.

- **Most misses are dustings.** Where the sources use strong words (heavy, good, roads closed, cars stuck), the model has 76% of 29 storms in its top 5% of days, and 90% in its top 10%. Where they only say light, dusting or isolated, 16% of 61. The model was taught to look for snow that whitens at least a tenth of the ground and is still there at the next clear look. A dusting on the highest peaks is a different thing.
- **The 5% mark was set badly.** About 10% of days in the logged winters have a report, so 5% of days cannot hold them all. The mark stays as written and was missed.
- **Some days are plainly missed.** On 7 August 2021, 25 September 2019, and 14 August and 15 September 2017 the model ranked the day among its lowest tenth. NOAA's snowfall ranked the last three much higher, though still outside its top 5%.

## What it cannot show

- Whether the forecast expects the right number of snowfalls. The failed fifth condition of `docs/SNOWFALL_1_RESULTS.md` is still open.
- Snow nobody wrote down. Reports follow roads, resorts, hikers and webcams. Before 2013 almost only large storms are listed, and none for 2000, 2003, 2005, 2009 or 2010.
- Full independence from satellites. Most log entries do not say what they rest on, and the forum also uses satellite pictures.
- Exact days. Overnight snow may be logged a day late.
- The pages were read through a tool that summarises them, so a wrong date is possible. Only storms with two sources were cross-checked.

## What it means

The gain over NOAA in the first exam was a gain at saying whether *lasting* snow will be seen from space. On the day snow starts, most of the skill is NOAA's, plus the height of the ground. The next version should learn from dated reports as well as satellites, treat dustings and lasting snow as two separate forecasts, and keep the simple height correction as the rival to beat. These dates are now used, so a claim from that version needs dates not yet seen: Professor Grab's list, station records, or the test winters.
