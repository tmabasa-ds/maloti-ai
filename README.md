# The live winter of 2027

Written by the workflow `live.yml` on the branch `main`, never by hand. The rules are in `docs/LIVE_2027_DESIGN.md` there.

- `outlooks/DAY.json`: the chances for the morning of DAY, made the afternoon before. Never replaced.
- `proofs/DAY.json`: the proof that the file was in Sigstore's public log, and when. `attested.json` lists the times.
- `forecasts/` and `viirs/`: the forecasts and satellite measurements each day was made from, cut to the study area.
- `judges/` and `scores.json`: what the satellites saw afterwards, and the scores.

Check a file yourself: `gh attestation verify outlooks/DAY.json --repo tmabasa-ds/maloti-ai`

This is research, not a warning and not travel or safety advice.
