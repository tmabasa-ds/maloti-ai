# Radar 1: results

Rules, committed first: `docs/RADAR_1_DESIGN.md`. Numbers: `data/practice/radar1.json`. Winters 2018, 2019 and 2021 to 2024, one look at each gate. 2025 and 2026 were not read.

**Radar missed all three conditions. It should not be built into the snow map or the forecast.**

| Gate | Needed | Got |
|---|---|---|
| 1. Sees snow under cloud | catches 50% of snowy site-passes at 5% false alarms | **37%** [22, 53], missed |
| 2. Improves the daily snow map on days with a pass | less error, range above zero | **1.6%** [-0.6, 3.5], missed |
| 3. Improves the forecast (Sentinel-2) | at least 2% less error, range above zero | **-0.5%** [-4.0, 2.9], missed |

- Gate 1 rests on 108 snowy site-passes on 36 days, so its range is wide and just reaches 50%. On clear days radar did no better: 33%.
- Of the 282 cases where snow arrived under the cloud, the ones that matter most, radar caught 15%. Some of those passes came before the snow fell, so the true figure may be higher.
- Over every hidden day, not only those with a pass, the map with radar was no better: -0.4% [-2.1, 0.8].
- Gate 3 used a small correction on top of the published model, not a full retraining.

## Why it fails here

**Too few passes.** Of 3,442 site-days with snow probably hidden under cloud, 479 (14%) had a radar pass that day. An afterthought sets the ceiling: a radar that was never wrong would remove at most 15% of the map's error on hidden days with two satellites (2018 and 2019), and 13% with one (2022 to 2024). It could do a little more if one good pass also helped the days after it.

**The expected signal is not there.** The usual method looks for wet snow making the ground at least 2 dB darker. Here snowy sites were on average about 1 to 2 dB **brighter**, and that held where Sentinel-2 saw snow over more than 60% of the site (1.1 dB brighter that day, 1.7 dB the evening or dawn before; 18 days in all). The fixed rule caught 1% of snowy site-passes. The likely reason, not proven, is that Maloti snow is thin and patchy over wet soil, and passes come at about 18:40 or 05:00 local time, when melting has slowed or the snow has refrozen. What the small model did catch may be partly wet ground after a storm rather than snow.

## Claims checked

- *"Maloti snow is often wet, which radar picks up best."* Not supported by the radar.
- *"Radar passes only every several days."* True, and it matters: 14 to 30 passes per site in 153 days.
- *"ECMWF's snow map leans on a satellite product that only covers the Northern Hemisphere."* True, but [ECMWF](https://confluence.ecmwf.int/x/pZclK) also does not use that product above 1,500 m, so it would not help most of our sites even if it reached them. This does not show how good ECMWF's snow map is here.
- *Has anyone done this here?* A short search found no radar snow study of Lesotho or the Drakensberg. The [main satellite snow study of Lesotho](https://doi.org/10.3390/rs8060448) uses optical images. That is not proof that none exists.

## Limits

- "Snow under cloud" means the last clear look, up to two days before, and the next, up to two days after, both showed snow. Nobody checked the ground.
- The design said the archive has no dawn passes here. That was true of 2022 to 2024, the years checked by then. 2018, 2019 and part of 2021 do have them, and they were used.
- 80 m cells over a 6 km box. A finer method, or a longer-wave radar, was not tried.

## Rebuild

    for y in $(seq 2018 2024); do python scripts/data/sentinel1_boxes.py --year $y --out boxes/boxes_$y.npz; done
    python scripts/data/radar_run.py --boxes boxes --gefs-dir gefs --every every.pkl --work /tmp/radar

About 5 minutes to download and half a minute to score. Needs `rasterio`.
