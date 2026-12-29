# Round 9: a better taught VIIRS reader

Written and committed on 29 December 2026 before it was run. Round 8 (`docs/ROUND_8_RESULTS.md`) found that the VIIRS reader sees less snow than the MODIS one, and it had one or two winters of Sentinel-2 mornings to learn from. This is tried on the same two winters, 2023 and 2024, that showed the weakness, so a gain is a reason to use it, not proof. 2025 and 2026 are not read.

**Change.** The VIIRS reader also learns from the MODIS reader: for every day of the other winters, what that reader made of the site (cloud, bare or snow, and how much). Those rows count one fifth of a Sentinel-2 row. Aqua passes at the same time of day as VIIRS, Terra three hours earlier, so some of these lessons are wrong, which is why they count less. The winter being read teaches neither reader. The model `eyes` is unchanged.

**One version, one look.** It replaces the round 8 reader only if, on Sentinel-2:

1. the reader finds more of the snowy mornings over the two winters together, with at most 1% of bare mornings read as snow, and
2. the VIIRS-only outlook (`eyes_viirs`) and the afternoon outlook both have less error than with the round 8 reader.

Round 8's condition 1, a clear lead over NOAA and ECMWF averaged together, is scored again and reported, but a pass now would come on a second try and will be described that way.
