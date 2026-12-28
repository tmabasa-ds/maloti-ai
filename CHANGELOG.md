# Changelog

## Unreleased

- Practice winters 2000 to 2024 (without 2020) on NOAA GEFSv12 forecasts: download, 97 sites chosen by elevation, MODIS labels, mountain features, scoring and a power calculation. Results in `docs/PRACTICE_RESULTS.md`; a proposed new test plan in `docs/PROTOCOL_2_PROPOSAL.md`. Protocol 1.2.1 is unchanged.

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
