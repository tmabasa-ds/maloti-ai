# Round 8: the satellites that carry on, and a stronger model

Written and committed on 29 December 2026 before any VIIRS value was compared with snow and before any model below was fitted. The winters 2021 to 2024 have been read many times, so nothing here is a blind test. 2025 and 2026 are not read, and nothing is locked.

## Correction first

`docs/HOSTILE_REVIEW.md` says the open VIIRS archives hold only 2026. That is wrong. NOAA's buckets on AWS hold the raw sensor files for the whole winters of 2023 and 2024 from three satellites (Suomi NPP, NOAA-20, and NOAA-21), and from mid August 2022 for the first two. No login is needed.

## Part A: can the outlook run without Terra and Aqua?

Terra stopped new observations on 1 December 2026 and Aqua is near its end. VIIRS carries on.

**Reading.** `scripts/data/viirs_raw.py` summarises five bands for every pass over every site. A reader learns from Sentinel-2, pass by pass, the same three things the MODIS reader learns: cloud or not, snow or not, and how much. The satellite's name is not an input. For 2023 it learns from the other winters (part of 2022, and 2024), and for 2024 from part of 2022 and 2023. A day's reading is the mean chance of cloud over its passes; snow and amount are averaged with the chance of a clear view as weight. A day is clear when the chance of cloud is below 50%, as before.

**Model.** `eyes` is `alike` without the ten or so inputs that come straight from NASA's MODIS snow maps. What is left comes from a reader, NOAA's forecast and the terrain, so any satellite with a reader can feed it. It is trained on the MODIS readings of 2000 to 2022 and then given VIIRS readings, which it has never seen, for 2023 and 2024. No VIIRS morning trains it.

**Scored** on Sentinel-2 mornings of 2023 and 2024, all on the same mornings:

- `eyes_viirs`: the model fed by VIIRS alone. The one that matters.
- `eyes_modis`: the same model fed by Terra and Aqua.
- `alike`: today's model, trained on the same winters.
- Rivals without satellites, given every advantage: NOAA with terrain (`noaa_terrain_wide`), the best ECMWF with terrain from `docs/ECMWF_RIVAL_DESIGN.md` picked after seeing them all, and `both_agencies`, the plain average of those two chances.
- `satellite_viirs`: VIIRS looks and season, no forecast and no terrain.

**Passes** only if, on Sentinel-2:

1. `eyes_viirs` has clearly less error than each of the three rivals without satellites (range above zero, drawing winters and then days), and
2. `eyes_viirs` has at most 10% more error than `alike`.

With only two winters the ranges lean on days more than on winters. That is said beside every number. Also reported, deciding nothing: Landsat, our own record, each winter on its own, how often each reader finds the snow Sentinel-2 sees, and one satellite at a time.

**A fresher look.** Today's rule uses an image from two mornings before. VIIRS file names carry the time each file was made, so we can measure how soon it arrives. `eyes_viirs_fresh` is the same with the image from the day before, as an outlook made in the afternoon could have. It is reported with that caveat: a rival could then use a newer forecast run too, and ours does not either.

## Part B: a stronger model

The trees see one site at a time and a hand-made summary of the past. `storm` is a small neural network that sees all 97 sites on the same day and the last ten days of readings and forecasts at each, and can learn for itself how snow at one place speaks for another.

- **Choice** on our own record, 2000 to 2019, only. Five groups of four winters, each held out in turn. The readers never saw the winter being scored. `alike` is refitted on the same groups.
- Candidates: `storm` (average of three seeds) and `storm_alike` (the plain average of the chances of `storm` and `alike`). One size and one set of training settings, fixed on the first group's own training winters and not on any held-out winter.
- A candidate goes on only if its error is clearly lower than `alike` on those 20 winters (range above zero). If both do, the lower one goes on.
- It is then trained on 2000 to 2019 and scored once on 2021 to 2024. It becomes the model only if it also has less error than `alike` on Sentinel-2 and on our own record, and its average chance on each is at least as close to what was seen.

If nothing passes, `alike` stays and this page says so.

## Rivals for the model as it stands

`both_agencies` is also scored against `alike` on 2021 to 2024. No earlier rival had both forecasts. If `alike` does not clearly beat it on Sentinel-2 and on our own record, the website must say so.

## Added after part A was scored, before the comparison below was

Part A's fresher look (`eyes_viirs_fresh`) did well, but its rivals were held to a forecast run they could have replaced by then. An outlook made at 15:45 South African time can use that day's early afternoon image, and also NOAA's 06 UTC run. So both sides get that run (`scripts/data/gefs_later.py`): the 6-hour periods it covers replace those of the 00 UTC run, and the first period stays. Nothing is trained again.

- Ours, `afternoon`: yesterday's VIIRS image and the 06 UTC run. Rival: `noaa_terrain_wide` with the 06 UTC run.
- It **holds** if the range is above zero on Sentinel-2 and on our own record, winters 2023 and 2024. This follows from having seen that the fresher look helps, so it is a check on a claim and not a new test.
- ECMWF's later runs are not in our archive for these winters, so no claim is made against ECMWF for the afternoon outlook.
