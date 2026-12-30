# A tougher ECMWF rival

Written and committed before any of these rivals was fitted. The claim against ECMWF will be read closely, so it needs a strong rival. The hostile review (`docs/HOSTILE_REVIEW.md`) found that our NOAA rival was weak. This asks the same of ECMWF. It comes after the exam winters have been read many times: it can take a claim away, but it is not a new test. 2025 and 2026 are not read.

## Was the ECMWF rival weak?

**Yes, in part.** Unlike the old NOAA rival, its temperature had been moved to the site's real height. But it became a chance through a curve with one input (two for snow on the ground). It was never told height, slope, aspect or season, and learned nothing about how the mountains change the snow, while ours did.

## The tougher rivals

ECMWF's forecast with the terrain, and no satellite image: snow in the run, rain and snow together, mean and lowest temperature, freezing level, melt, running snowpack, fading memories of the last 3 and 10 days' snow, snow on each of the last three days, all at the site's real height; plus height, slope, aspect and season. The ensemble also has the share of members with heavy snow and their spread. Wind and moisture are left out, as the archives lack them for some winters.

| Rival | Winters it learns from |
|---|---|
| `ifs_past` | main forecast, 2016 to 2019, before the exam like ours |
| `ifs_most` | main forecast, every winter but the one scored, so 7 winters, exam winters among them |
| `ens_most` | five-member ensemble, the same way, 5 winters |

The last two are more than fair: they learn from recent winters that ours never saw. Each comes in two forms, with the same trees as our model and as the average of those trees and a logistic curve. Snowfall uses our snowfall model's own recipe (its logistic and its trees), so there the form is the average, and the trees alone.

## What counts

The headline is our error against **the rival that does best on that judge**, picked after seeing all of them, which favours ECMWF. Ranges draw winters and then days within them (`review.compare`), as on the website.

- **Snow on the ground** (`alike`): Sentinel-2 leads, then our own record, then Landsat.
- **Snowfall** (`blend_days`): Sentinel-2 leads, then our own record.
- A claim **survives** only if the range against the best rival is above zero on Sentinel-2 and on our own record.

Also reported: NOAA with terrain against ECMWF with terrain, neither with satellite images, which shows whose weather forecast is better here once both know the mountains. And our snowfall model trained on 2016 to 2019 only, against `ifs_past`, so that both had the same winters.

Wording of the opening paragraph edited on 30 December 2026. The rules are unchanged.
