# Checking the snowfall forecast against reported dates

Written and committed before the search for dates began. Jack asked on 29 December 2026 for the forecast to be checked against real dates, with the list built here from public sources. The model is the one already scored in `docs/SNOWFALL_1_RESULTS.md`; nothing in it changes. 2025 and 2026 are left out, and any date found in them is not recorded.

What was known beforehand: the exam results, and the forecast chances on the 26 station-days printed in the station check. No other chance on a named day had been looked at. The list is finished and committed before any chance is read.

## What goes on the list

A row is one snowfall at one place: first and last day of snow, place, latitude and longitude, source title, address, and the words that support it. It goes in only if

- the source says snow **fell** or settled (not a forecast or a warning), and gives a day or a range of at most 3 days;
- the place lies in or within 60 km of the 97 study sites, or the source names the Lesotho highlands, the Maloti or the Drakensberg in general (then the whole study area is used);
- it is in May to September, 2000 to 2019 or 2021 to 2024.

Satellite snow products do not count, because the model learned from satellites. Dated satellite pictures described by a person (such as NASA Earth Observatory) are kept but marked `satellite`, and left out of the main result. Rows from several sources for the same storm are merged into one **storm**: days no more than one apart. Doubtful dates are left out and listed with the reason.

## How the forecast is judged

Each winter's chances come from a model that never saw that winter: held out for 2000 to 2019, the exam model for 2021 to 2024. For each day, the area chance is the average over study sites within 60 km of the place, or over all sites when the source is general. A UTC day of snow is matched to the forecast issued at 00 UTC that day.

1. **Main measure.** The share of storms with at least one reported day among the highest 5% of days for that area. Pure guessing would find about 5% per day, so the share a random forecast would reach is worked out by moving each storm to random dates in the same months, 2,000 times.
2. The same at the highest 2% and 10%.
3. The same for `noaa` and `season`, and the difference between the model and `noaa` with an interval from resampling storms.

**Written expectation:** the model should find at least 80% of storms in its top 5% of days, and more than `season`. Whether it beats `noaa` here is reported either way.

## What this cannot show

News reports lean towards big storms, roads, towns and recent years. So the list says nothing about small falls, and a high chance on an unreported day is not proof of a false alarm. It cannot test whether the model expects the right number of snowfalls.

## Added after the search and before any chance was read

The search found more than news. The hikers' forum Vertical Endeavour keeps a yearly Drakensberg snow log that sets out to list **every** fall, small ones included, and a paper by Marinaki and Fitchett (2024) lists Lesotho snowfall days for 2017 to 2022. So one more measure is possible, for the winters with a full log that could be read (2013 to 2019 and 2021 to 2024):

4. **Days called.** Take the forecast's highest days over the whole study area, as many as there are reported days in those winters. Report how many fall on a reported day or the day beside one, for the model, `noaa` and `season`, and by chance. A called day away from every report is a possible false alarm, or a fall nobody wrote down.

Limits known now: some log entries rest partly on satellite pictures and most do not say, so the log is not fully independent of satellites. Entries that name only a satellite picture are marked `satellite` and left out. The logs were read through a tool that summarises web pages, and entries were cross-checked only where two sources cover the same storm. In the paper's table the year of some dates could not be read with certainty; those dates are left out. The logs for 2010 and most of 2011 could not be opened.

Left out as doubtful: 15 September 2012 (the log gives no words with it), 25 June 2009 (a newspaper photo, place unclear), 29 June 2001 and 13 June 2002 (dates inferred by a source from later satellite images), about 17 to 22 July 2002 beyond the two days given, late June 2023 near Bilanjil ("last week"), and every entry that gives only a month.
