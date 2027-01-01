# Changelog

## Unreleased

- The snow map's second step, version 2 (`docs/SNOW_MAP_2_DESIGN.md`, `docs/SNOW_MAP_2_RESULTS.md`, `src/maloti/looks.py`, `scripts/map/second.py`): it now knows what the VIIRS satellites last saw of each 500 m square. 46% less error than version 1 on 2025 and 2026 (winters used before), and big storms come out at 87% of their seen area instead of 71%. The map page and the daily map use it. The live run is unchanged.

- The snow map (`docs/SNOW_MAP_DESIGN.md`, `docs/SNOW_MAP_RESULTS.md`, `src/maloti/everywhere.py`, `src/maloti/fine.py`, `scripts/map/`): the live run's model asked about any place in the range, and a second step that places the snow in 500 m squares. At 3,158 places at least 6 km from every site it makes 70% less error than NOAA's forecast with the terrain and 19% less than the satellites alone (Sentinel-2, 2025 and 2026, winters used before). New Map page. A separate workflow makes the next morning's map from May 2027. The model of the live run, its scoring and protocol 1.2.1 are unchanged.

- Website review: all 97 sites are now on the maps (one was off the bottom edge), and the border comes from OpenStreetMap, which moves four sites near it from South Africa to Lesotho (85 and 12, not 81 and 16). Winter charts fit a phone. Data credits, link previews and page descriptions added. `docs/README.md` lists every experiment. Stray package files removed. Scores are unchanged.

- One to five days ahead (`docs/LEAD_TIMES_DESIGN.md`, `docs/LEAD_TIMES_RESULTS.md`, `src/maloti/leads.py`): the blind test's model, taught once per lead, still makes 24% less error than NOAA's and ECMWF's forecasts with the terrain five days ahead (Sentinel-2, 2021 to 2026, winters used before). For new snow on bare ground the rule is met one day ahead only. The Results page shows both. Protocol 1.2.1 and the live run are unchanged.

- The blind test (`docs/BLIND_TEST.md`, `docs/BLIND_TEST_RESULTS.md`): the model, rules and pass mark were frozen and publicly logged, then the winters of 2025 and 2026 were opened and scored once. **Passed.** Error on Sentinel-2 is 54% below NOAA's forecast with the terrain and 38% below the satellites alone. The website and README now lead with it. Those winters are used and can never be a blind test again. Protocol 1.2.1 is unchanged.

- Round 9 (`docs/ROUND_9_RESULTS.md`): the VIIRS snow reader also learns from the MODIS reader. It finds 55% of Sentinel-2's snowy mornings instead of 50%, and VIIRS alone is now level with Terra and Aqua on Sentinel-2. A small gain on two winters already used.

- Round 8 (`docs/ROUND_8_RESULTS.md`): the outlook on VIIRS alone, the satellites that carry on after Terra and Aqua, from NOAA's open archive with no login (`scripts/data/viirs_raw.py`, `src/maloti/round8.py`). It comes within 3% of today's model but misses one of two conditions. An afternoon outlook with the same day's image keeps its lead over NOAA's forecast with the terrain, and `scripts/data/outlook_run.py` makes one from raw files in about 30 seconds. A neural network (`src/maloti/storm.py`, needs the `net` extra) was not accepted. The published model and protocol 1.2.1 are unchanged.

- Hostile review (`docs/HOSTILE_REVIEW.md`): the scores now lead with a tougher rival, NOAA's forecast with the terrain and no satellites (`src/maloti/review.py`), and ranges that draw days as well as winters. The website leads with Sentinel-2, states what the scores do not show, and lists every round with its misses. The draft pass mark is harder. The model and protocol 1.2.1 are unchanged.

- Round 7 (`docs/ROUND_7_RESULTS.md`): the model `alike` (`src/maloti/round7.py`) passed all four conditions on a fresh exam, trained on 2000 to 2019 and judged once on Landsat and Sentinel-2 from 2021 to 2024. It is now the published development model. Landsat Collection 2 comes from Microsoft Planetary Computer (`scripts/data/landsat_c2.py`). Protocol 1.2.1 is unchanged.

- Round 6 (`docs/ROUND_6_RESULTS.md`): larger trees and the snow reader's view of each of the last five days. Stronger again, but not accepted: one of four conditions missed, so the published model stays.

- Rounds 4 and 5 (`docs/ROUND_4_5_RESULTS.md`): the Terra snow map marks most heavy snow as cloud. A snow reader taught by Sentinel-2 recovers it from the raw measurements of Terra and Aqua (`src/maloti/round4.py`), and the model now knows how much snow was left at the last clear reading, the melt and snowfall since, and the reading before (`src/maloti/round5.py`). Landsat 5, 7 and 8 judge every winter from 2000 to 2019 without teaching anything (`scripts/data/landsat_check.py`). Protocol 1.2.1 is unchanged.

- The fairer snow rule (NDSI at least 0.1) is now the main rule for the development scores, the website and the draft plan. Published scores come from `scripts/data/main_scores.py`, with rivals that see the same satellites as the model. The Results page shows Sentinel-2 as referee and what counts as snow. Protocol 1.2.1 is unchanged.

- Round 3 on the development winters (`docs/ROUND_3_RESULTS.md`): inputs for snowfall and warmth since the last satellite look, nearby looks and MODIS Aqua; a second snow rule (NDSI at least 0.1) scored beside the current one; every model also scored against Sentinel-2. Protocol 1.2.1 is unchanged.

- Website: the winters timeline and the stage-by-stage climb on the Overview page are now one section. The study plan's fingerprint grid is shown only once the plan is locked.

- Terra's snow label checked against Sentinel-2 (`scripts/data/sentinel2_check.py`) and the round 3 design written before scoring (`docs/ROUND_3_DESIGN.md`). Workflow `aqua-labels` builds MODIS Aqua snow maps for the development winters.

- Development winters 2000 to 2024 (without 2020) on NOAA GEFSv12 forecasts: download, 97 sites chosen by elevation, MODIS labels, mountain features, scoring and a power calculation. Results in `docs/DEVELOPMENT_RESULTS.md`; a draft new test plan in `docs/PROTOCOL_2_PROPOSAL.md`. Protocol 1.2.1 is unchanged.

- Website: the 24 development winters and their scores on the Overview, Results and Sites pages, generated by `scripts/site/practice_summary.py`. Removes the nine-winter section, the ECMWF download progress and claims of a daily forecast; says the study plan is a draft.

- TIGGE fetch keeps at most two requests in the ECMWF queue. It used to resubmit the whole plan every few minutes; ECMWF rejected all but about two each time (roughly 2,000 rejected requests per run from 18 to 28 December).

### Protocol 1.2.1: resumable TIGGE fetch

- `maloti fetch-tigge --years ...` puts every request into the ECMWF Data Store queue once, records the job ids in `cache/tigge_jobs.json`, downloads what has finished, and stops after `--max-wait-min` with exit code 3 while work is still queued. A rerun collects instead of queueing again, and adopts jobs an earlier run left queued.
- Data ECMWF cannot serve (the first run hit a damaged tape for May 2017) is retried day by day; days it still cannot serve are written to `weather_<year>_lead1.unavailable.json`, excluded from development with `maloti dev --unavailable`, and listed in the record. Never imputed; refused for test seasons. Protocol `tigge.unavailable_at_source` states the rule.
- `dev-run` runs as one fetch job, never cancels itself, and resumes every 2 hours while `.github/dev-run-pending` is on main. It publishes the record and removes the marker when done.
- Client: `ecmwf-datastores-client` replaces `cdsapi`.

### Protocol 1.2.0 (before the freeze)

Changes the protocol, so its hash changes; no lock existed yet. NDSI 0.4 and the sealed 2025 and 2026 labels are unchanged.

- Development seasons 2016 to 2024 (was 2024 only): 93 snow site-days at NDSI 0.4 instead of 5. Both stages train on them.
- Forecast provider: ECMWF control forecast from TIGGE (`maloti fetch --provider tigge`, `src/maloti/providers/tigge.py`), CC BY 4.0, for every season. New `tigge` protocol section with the conversions. Attestation `hourly_accumulation_is_preceding_hour` replaced by `accumulations_start_at_step_zero`.
- Labels: `scripts/data/modis_labels_pc.py` reproduces the Earth Engine export from Planetary Computer and refuses test seasons; `scripts/data/count_events.py` counts events and compares with Earth Engine. Workflow `labels-earlier`.
- Workflow `dev-run` now fetches 2016 to 2024 from TIGGE (needs the `ECMWF_DATASTORES_KEY` secret) and publishes the record only from main.

### Protocol 1.1.0 (before the freeze)

Changes the protocol, so its hash changes; no lock existed yet. Scores for the existing six models are unchanged (golden tests pass).

- Lead times: 2 to 5 days as pre-registered secondary endpoints. `maloti fetch --lead-days N`, a `lead_days` column in weather files (files without it count as 1 day), and a `secondary_leads` section in every stage record with its own three checks and verdict.
- Snow label: NDSI at least 0.4 instead of above 0, with the 0.1 label exported for a sensitivity rerun. Observation files must carry `ndsi_threshold`, checked against the protocol.
- Cloud on storm days: new `storm_visibility` audit table and stage section, built from forecast storms only, so it never reads sealed labels. Shown on the Sites page of the report.
- Persistence rival: new `persistence` and `terrain_persistence` models; a `rival` section with the product check; a new attestation, `persistence_image_available_before_issue`.
- VIIRS successor: `maloti viirs-points`, `maloti viirs-aggregate` (NASA AppEEARS route) and `maloti crosswalk` for the pre-registered handover rule.
- Dependency: scikit-learn below 1.10 (see DECISIONS 12).
- Tests: 94 to 114.

### Hardening

Hardening for real use. No change to the protocol, the verdict rule or any scoring code.

- Provider: retries with exponential backoff on rate limits (429), server errors and dropped connections; a User-Agent that names the tool and version; cache and provenance files written crash-safe (provenance first); an unreadable cache file is refetched instead of blocking every rerun; all files read and written as UTF-8 (Windows default encodings could differ).
- Files: lock, attestations, run records and report data are written atomically, so an interrupted run cannot leave a half-written record.
- CLI: readable one-line errors with a hint instead of tracebacks; `--debug` restores tracebacks; `--version`; exit codes 0 (ok), 1 (error), 2 (stopped by a protocol gate), 130 (interrupted); an unknown stage name is rejected before anything else.
- `maloti demo` works from any folder after installation, using a protocol copy bundled in the package (a test keeps it identical to `protocol/protocol.json`).
- Report: legend on the calibration chart; the site map no longer overlaps its caption.
- Packaging: single version source, package metadata, CI builds the wheel, installs it in a clean environment and runs the demo from another folder.
- Website: new `web/` Next.js (App Router, TypeScript) static site presenting the research record, installable as a PWA, with a build that rejects unknown record schemas and a contract test that guards the engine's record shape.
- Tests: 77 to 94, including the CLI, retry and crash-safety paths.

## 0.2.0

Rebuilt as a package with a hashed protocol, sealed test stages, provider attestations and a three-check verdict. See docs/DECISIONS.md.
