# Data pipeline notes

Updated 2026-12-10.

## Setup and baseline

- Work is based on `claude/project-thread-tkcui4`, the open PR 1 branch with protocol 1.1.0.
- The clean baseline on Python 3.13.1 passed: `python -m pytest -q` reported 114 passed.
- After the pipeline work, `python -m pytest -q` passed with 127 tests, and `ruff check .` passed.
- No satellite observations, forecast inputs, or station CSVs have been downloaded by this work yet. The committed closure table is sourced event metadata, not a snow label or weather input.
- No 2025 or 2026 snow-label values have been opened, printed, sampled, plotted, summarized, or scored.

## ECMWF Open Data

- ECMWF's public AWS registry identifies the source as the `ecmwf-forecasts` bucket in `eu-central-1`. It is CC BY 4.0 with ECMWF Terms of Use. Commercial use is allowed with attribution. See https://registry.opendata.aws/ecmwf-forecasts/ and https://www.ecmwf.int/en/forecasts/datasets/open-data.
- The official filename reference gives the `0p25` deterministic path ending in `-oper-fc.grib2`, the ensemble path ending in `-enfo-ef.grib2`, and JSON-lines `.index` sidecars containing byte offsets and lengths. See https://confluence.ecmwf.int/spaces/DAC/pages/738041083/ECMWF+open+data+getting+the+data and https://confluence.ecmwf.int/spaces/DAC/pages/738041084/ECMWF+open+data+file+naming+and+formats.
- ECMWF lists `tp`, `sf`, `sd`, `2t`, `2d`, `10u`, `10v` and `ptype` as surface parameters. The official page does not establish the first historical date at which `sf` and `sd` are present. That date still needs a successful index probe.
- IFS 00 UTC output is every 3 hours through 144 hours. The protocol's Open-Meteo window starts at run +1 hour. ECMWF's 3-hour output cannot exactly reproduce that start without allocating a 3-hour accumulation to hourly values. The pipeline must not silently interpolate or impute this difference. Exact precipitation and temperature comparison over the protocol window is pending a decision about a documented common window.
- IFS Cycle 50r1 changed ensemble control handling in May 2026. Earlier mirrored ensemble files contain 50 perturbed members and one control member. From 50r1 onward, the control is served as `oper/fc`; there is no separate `enfo/cf` file. See https://confluence.ecmwf.int/plugins/viewsource/viewpagesrc.action?pageId=663004119. The brief's generic request for both `pf` and `cf` must be reconciled with this cycle change before producing an ensemble archive.
- ECMWF documents 0.1-degree IFS output from 20 October 2026. Those files split surface and pressure-level fields with `-sfc` and `-pl` suffixes. The 0.25-degree product remains combined. See https://www.ecmwf.int/en/forecasts/datasets/open-data.
- Initial requests to AWS and its listed CloudFront distribution for one public 2024 index returned HTTP 503 `SlowDown`. Four retries with 5, 10 and 20 second backoff also returned `SlowDown`. The AWS history, the first `sf`/`sd` date, and the hourly file contents have therefore not been verified from the bucket in this run.
- The Open Data portal is documented as a rolling archive of the latest 12 forecast runs. The historical extent of the AWS replica has not yet been confirmed. See https://www.ecmwf.int/en/forecasts/datasets/open-data.
- `scripts/data/ecmwf_backfill.py` now has resumable index and byte-range caching, strict range checks, field/unit helpers, crop-only GRIB decoding, Parquet output, and incremental provenance. It has not been run because the bucket returned repeated `SlowDown` responses. It archives only the deterministic 0.25-degree box fields; no engine weather CSV is emitted.
- `scripts/data/ecmwf_daily.py` reuses the same HRES box path, skips a run only when its manifest hash matches, and prints a Task Scheduler command without registering a task. Ensemble files and the 0.1-degree product are not implemented because their current paths and index availability could not be verified during the AWS throttling window; the 50r1 control change also means the prompt's generic `cf` request is not accurate for the current cycle.
- Install the optional decoder and Parquet dependencies with `pip install -e ".[data]"`; run one season with `python -m scripts.data.ecmwf_backfill --year 2024` or one current cycle with `python -m scripts.data.ecmwf_daily`.
- The native 3-hour fields cannot produce the protocol's run +1-hour site weather window without interpolation. The code rejects unsupported native windows, and the site-summary/2024 comparison are blocked until a documented common window is approved. This would require a protocol proposal; the protocol was not changed.
- No GRIB payload is written to disk. Completed range data are hashed in memory, cropped to the requested box, and only that crop is cached. Index files, crop caches, intermediate data, and logs are ignored by Git.

## Closure events

- `data/events/closures.csv` contains 11 verified status rows from 21–22 September 2024 and 10–11 June 2025. The BMA notice says Sani Pass, Boesmansnek and Monontsha closed on 21 September due to persistent snowfall. The GCIS notice says operations resumed at affected ports except Sani Pass, and lists Boesmansnek and Monontsha as alternatives. SAnews reports the Van Reenen's Pass reopening on 22 September. June 2025 SAnews notices identify the N2, R603 and R58 closure segments due to snow.
- Reopening dates use the date of the same-day notice. The sources do not give a reopening date for Sani Pass or the listed June 2025 road closures, so none is recorded. All cited government and SAnews pages were opened on 2026-12-10.

## SAEON station metadata

- Official metadata pages exposed 11 weather-related records for the Cathedral Peak AWS, Mike's Pass MET AWS, and Vulture's Retreat High Altitude AWS. Dataset DOI, variable, period, station coordinates, elevation, CC BY-SA 4.0 licence, and the documented download URL are recorded in `data/manifests/saeon-stations.json`.
- Searches for Witsieshoek and Mont-aux-Sources did not surface matching SAEON Observations Database records. This is a search result, not proof that records do not exist.
- The documented dataset download page returned its HTML interface and states that login is required to enable downloads. No account was created or used, the HTML response was deleted, and no SAEON data CSV was produced. Jack needs to download these datasets with an existing SAEON login before normalization to UTC or row-count checks.

## Not yet produced

- Site and MODIS files for 2024 to 2026. Earth Engine project access and authentication are needed.
- Open-Meteo forecasts. The free tier is attested for thesis-only use, but five provider gates remain and `data/maloti_sites.csv` is missing.
- VIIRS points and crosswalk inputs. `maloti viirs-points` cannot run until `data/maloti_sites.csv` exists from the blocked Earth Engine export. AppEEARS also requires an existing NASA Earthdata login. No points file or crosswalk has been produced.
- ERA5-Land and Copernicus DEM comparisons. Earth Engine access is needed.
- SAEON station series. Dataset discovery is recorded, but the portal download requires an existing login; no station CSV has been downloaded.
- Before the licence attestation, `maloti status` listed six missing Open-Meteo attestations: licence tier, snow fields, hourly accumulation window, model id, MODIS acquisition date, and persistence-image availability. Forecast fetching was not attempted.
- On 2026-12-10, Jack supplied a screenshot of Open-Meteo's Free/Open-Access API page. The current pricing page says the free API is non-commercial only; the forecast data is CC BY 4.0. Its paid commercial plans include the Single Runs API only on Professional and Enterprise, not Standard. See https://open-meteo.com/en/pricing and https://open-meteo.com/en/licence.
- `maloti attest licence_confirmed yes` was recorded locally with the note that Free/Open-Access data is for non-commercial thesis use only and excluded from any commercial product. Five attestations remain missing (snow fields, hourly accumulation window, model id, MODIS acquisition date, and persistence-image availability). No forecasts were fetched; the sites CSV is also missing.
- No protocol files have been changed.
- `data/manifests/SHA256SUMS.txt` is empty because no final engine input was produced; the closure event table has its own hash in `closure-events.json`.
