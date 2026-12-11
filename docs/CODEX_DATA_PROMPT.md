# Codex task: build the Maloti AI data pipeline

You are working in the private repository `tmabasa-ds/maloti-ai` on Jack's Windows PC. Use PowerShell for every command you show or run. Read this whole file before you start. When this file and the repository disagree, the repository's code and `protocol/protocol.json` win; stop and report the conflict.

## 1. What the project is

Maloti AI asks one pre-registered question: does terrain-aware post-processing improve next-day snow-cover forecasts at 20 grid sites in the Maloti-Drakensberg (Lesotho and adjacent South Africa)? Forecasts are ECMWF IFS. The truth label is satellite snow cover. The public face is the Maloti Earth website. A commercial product is planned later, so licences matter now.

- Python package `maloti` in `src/maloti`, CLI `maloti` (`python -m maloti --help`).
- Protocol 1.1.0 is in PR 1, branch `claude/project-thread-tkcui4` (not yet merged to `main`). It adds lead days 2 to 5, the NDSI 0.4 snow threshold with a 0.1 sensitivity run, a persistence rival and the VIIRS successor label. **Base your work on that branch.** Create your own branch `codex/data-pipeline` from it. Do not push to `main` or to the PR 1 branch.
- Read first: `README.md`, `docs/protocol.md`, `docs/ARCHITECTURE.md`, `docs/DECISIONS.md`, `src/maloti/schemas.py`, `src/maloti/providers/openmeteo.py`, `src/maloti/viirs.py`, `earth_engine/export_snow.js`, `src/maloti/data/protocol.json`.
- No real data has ever been run. Everything in the repo today is synthetic.

### Sites

The 20 sites are a fixed grid defined in `earth_engine/export_snow.js`: latitudes -28.8, -29.1, -29.4, -29.7, -30.0 and longitudes 28.4, 28.7, 29.0, 29.3, ids `M{i}{j}` (row index of latitude, column index of longitude), each with a 3 km buffer. Use the bounding box lat -30.25 to -28.5, lon 28.0 to 29.75 for any gridded crop.

### Seasons and sealing

- Season months are May to September (`endpoint.season_months` = [5, 9]).
- Development year: 2024. Sealed test years: 2025 (stage `primary`) and 2026 (stage `model_upgrade`). 2027 is the future prospective season.
- The vault and ledger (`src/maloti/vault.py`) only work if nobody looks at sealed labels before `maloti freeze` and `maloti test`.

## 2. Hard rules

1. **Never look inside sealed snow labels.** You may download, hash and schema-check 2025 and 2026 observation files, and report row counts. Do not print, plot, summarise, sample or compute statistics from their `snow_pixel_share*` or `valid_fraction` columns, and do not run `maloti test`, `crosswalk` on 2025 or 2026, or anything that scores them. Weather forecasts for sealed years are not labels and may be checked normally.
2. **Never commit raw data, caches or secrets.** `data/*.csv`, `cache/`, `runs/`, `vault/`, `provenance/` are already in `.gitignore`. Add `data/raw/`, `data/interim/` and `*.grib2` to `.gitignore` before the first download. Keys, tokens and passwords live only in environment variables or the OS credential store (for example `earthaccess` reads `~/.netrc` or `EARTHDATA_USERNAME` / `EARTHDATA_PASSWORD`). Never write them into files in the repo, logs or manifests.
3. **Respect licences.** Record the licence of every file in its manifest (section 5). Do not redistribute Open-Meteo responses (free tier is non-commercial), SAWS data (no third parties) or anything marked "needs permission" below.
4. **Provenance for every download.** Each file gets a manifest entry with URL, retrieval time (UTC), SHA-256, byte size, licence and the command that produced it. Unhashed data does not exist.
5. **Log everything.** Every script writes a log to `data/logs/<script>_<UTC timestamp>.log` (gitignored) and prints a one-line summary at the end.
6. **No silent fallbacks or imputation.** Missing hours, days or fields are errors that stop the step, the same way `providers/openmeteo.py` behaves. Partial output goes to `*.partial.csv`, never to the final name.
7. **Do not change the protocol.** `protocol/protocol.json` and `src/maloti/data/protocol.json` are pre-registered. If a dataset needs a protocol change (for example a new forecast provider as the primary input), write the proposal in `docs/DATA_NOTES.md` and stop that step.
8. **Be gentle with servers.** Retry 429, 500, 502, 503 (including S3 `SlowDown`) and 504 with exponential backoff (start at 5 s, at least 4 attempts). Keep at least 1 second between requests to the same host unless the host documents otherwise. Make every step resumable from cache.
9. **Do not sign up for anything or send any email.** If a step needs a login, an API key or a reply from a person, stop that step and list it under "Needs Jack" in your final report.
10. **Do not invent URLs, product ids or column names.** Items marked *(unverified)* below must be checked against the official page before you rely on them; record what you found in `docs/DATA_NOTES.md`.

## 3. File layouts the engine expects

These come from `src/maloti/schemas.py`. A violation stops a run.

| File | Columns | Notes |
| --- | --- | --- |
| `data/maloti_sites.csv` | `site_id, latitude, longitude, elevation_m, slope_deg, aspect_sin, aspect_cos` | Unique `site_id`, no missing values. Produced by the Earth Engine export. |
| `data/maloti_snow_<year>.csv` (MODIS) | `site_id, date, valid_fraction, snow_pixel_share, snow_pixel_share_ndsi10, ndsi_threshold` | `ndsi_threshold` must equal 0.4 for every row. Fractions in 0 to 1; snow share never above valid fraction; one row per site and date. |
| VIIRS observation table (from `maloti viirs-aggregate`) | Same as MODIS plus `points`, `product` | `product` is the product and version as delivered, for example `VJ110A1.002`. |
| Weather, one file per lead (from `maloti fetch`) | `site_id, date, lead_days, run_utc, model, snowfall_cm, depth_end_m, depth_start_m, temp_min_c, temp_mean_c, positive_degree_hours, precip_mm, humidity_mean, wind_mean` (+ `source_hash, grid_lat, grid_lon, api_elevation_m`) | `run_utc` must equal `date` minus `lead_days` at 00 UTC; `model` must equal the protocol's `forecast.model` (`ecmwf_ifs`). |

The lock (`maloti freeze`) hashes the sites, observation and weather files with SHA-256 (`hash_inputs` in `vault.py`). Once frozen, any byte change in those files breaks the lock, so finish and verify inputs before freezing.

## 4. Datasets, ranked

Commercial column: "yes" means a sold product may use it under its licence with attribution.

| Rank | Dataset | Use here | Access (verified pages) | Licence and commercial use |
| --- | --- | --- | --- | --- |
| 1 | MODIS Terra MOD10A1.061 | Labels 2024 to 2026 (Terra science data ended 1 Dec 2026) | Earth Engine `MODIS/061/MOD10A1` via `earth_engine/export_snow.js`; NSIDC page https://nsidc.org/data/mod10a1 | NASA data, CC0 unless marked; cite. Yes |
| 2 | VIIRS snow cover v2: VNP10A1, VJ110A1, VJ210A1 (375 m daily) | Successor label for 2027; 2024 to 2026 crosswalk | NSIDC https://nsidc.org/data/vnp10a1 and https://nsidc.org/data/vj210a1/versions/2 (VJ210A1 from 10 Feb 2023). Route in code: AppEEARS point sampling *(AppEEARS URL unverified, find it from NASA Earthdata)*. Needs a free NASA Earthdata login | NASA, cite (VJ210A1 DOI 10.5067/IX3NQYYS3MOV). Yes |
| 3 | Open-Meteo Single Runs (ECMWF IFS) | Current forecast provider in the engine, thesis use | `maloti fetch`; https://open-meteo.com/en/pricing, https://open-meteo.com/en/licence | Data CC BY 4.0, but the free API is non-commercial only (600 calls/min, 5,000/h, 10,000/day). Thesis yes, product no |
| 4 | ECMWF open data archive on AWS (IFS HRES `oper`, ensemble `enfo`, AIFS) | Commercial-safe forecast source; ensemble for snowfall probability; rival/backup to Open-Meteo | Bucket `ecmwf-forecasts`, region eu-central-1, no account. Registry page https://registry.opendata.aws/ecmwf-forecasts/. Path pattern (verified by listing): `YYYYMMDD/00z/ifs/0p25/oper/YYYYMMDD000000-<step>h-oper-fc.grib2` with a JSON-lines `.index` beside each file (`param`, `levtype`, `step`, `_offset`, `_length`) | CC BY 4.0 plus ECMWF Terms of Use; commercial use and redistribution allowed (https://ecmwf.int/en/forecasts/datasets/open-data). Yes |
| 5 | ERA5-Land | Climatology, snowpack priors | Earth Engine catalog page https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_LAND_HOURLY (asset id `ECMWF/ERA5_LAND/HOURLY` *(unverified)*); or Copernicus CDS https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land | CC BY. Yes |
| 6 | SAEON observations | Station checks of forecast temperature and rain | Portal pages, for example https://observations.saeon.ac.za/dataset/info/obsdb.0000.054b with download https://observations.saeon.ac.za/query/data/dataset/obsdb.0000.054B | CC BY-SA 4.0. Validation only; keep out of product data (share-alike) |
| 7 | Copernicus DEM GLO-30 | Terrain cross-check against NASADEM | Earth Engine `COPERNICUS/DEM/GLO30_2024_1` (https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_DEM_GLO30_2024_1) | Free licence with required notice and disclaimer. Yes |
| 8 | Border and road closures | Dated snow-impact events | gov.za statements, for example https://www.gov.za/news/media-statements/border-management-authority-warns-travellers-about-ports-entry-closed-due (Sani Pass, Boesmansnek, Monontsha closed for snow, 21 Sep 2024) | Public facts; cite each source URL |
| 9 | Copernicus Global Snow Cover Extent, 1 km daily from 2025 | Second label for the crosswalk | Copernicus Data Space, S3 path `/eodata/CLMS/bio-geophysical/snow_cover_extent/sce_global_1km_daily_v1` (https://land.copernicus.eu/en/products/snow/snow-cover-global-v1-0-1km). Needs a free Copernicus Data Space account | Copernicus free and open, attribution. Yes |

Not for now (need permission or a request; do not download): SAWS, Lesotho Meteorological Services, Snow Report Southern Africa (site is copyright and marked "noai"), Afriski, EUMETSAT H SAF snow masks, UFS Afromontane Research Unit live stations. Not usable for Lesotho: Copernicus HR-S&I (Europe only), NOAA IMS (Northern Hemisphere only), SNODAS (US only), H SAF H10/H12/H13 (Europe only).

## 5. Provenance manifest

Write one manifest per source at `data/manifests/<source>.json` (commit these; they hold no licensed data). Structure:

```json
{
  "source": "ecmwf-open-data-aws",
  "licence": "CC-BY-4.0 + ECMWF Terms of Use",
  "commercial_use": "yes",
  "attribution": "Contains ECMWF open data, CC BY 4.0",
  "created_utc": "2026-12-11T09:00:00Z",
  "tool": "scripts/data/ecmwf_backfill.py",
  "files": [
    {"path": "data/raw/ecmwf/20240610/oper_24h_tp.grib2", "url": "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/...", "byte_range": "123-456",
     "retrieved_utc": "...", "bytes": 862244, "sha256": "..."}
  ],
  "outputs": [{"path": "data/interim/ecmwf_sites_2024.csv", "sha256": "...", "rows": 0}]
}
```

Also write `data/manifests/SHA256SUMS.txt` (one `<sha256>  <path>` line per final engine input) so Jack can check with `Get-FileHash -Algorithm SHA256`.

## 6. Tasks in priority order

Do them in this order. Each has a verification. Commit code, manifests and notes after each task with a clear message.

### Task 0. Set up

```powershell
git fetch origin claude/project-thread-tkcui4
git switch -c codex/data-pipeline origin/claude/project-thread-tkcui4
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m pytest -q
```

Verify: tests pass before you change anything. If they fail, stop and report. Then add the `.gitignore` lines from rule 2 and create `scripts/data/`, `data/manifests/`, `docs/DATA_NOTES.md`.

### Task 1. Earth Engine re-export of sites and MODIS labels (needs Jack)

The PR 1 version of `earth_engine/export_snow.js` adds the `ndsi_threshold` column and the `snow_pixel_share_ndsi10` sensitivity column. Earlier exports lack them and are rejected by the engine.

- Jack runs the script in the Earth Engine Code Editor under his own Earth Engine project, or you port it to the `earthengine-api` Python package using his existing authentication (`earthengine authenticate` must be done by Jack). Keep the logic identical: NASADEM terrain at 30 m, MOD10A1 NDSI at 500 m, valid = NDSI 0 to 100 and Basic QA at most 1 and algorithm flag bit 0 clear, threshold 40 and 10, seasons 1 May to 30 Sep for 2024, 2025, 2026.
- Outputs: `data/maloti_sites.csv`, `data/maloti_snow_2024.csv`, `data/maloti_snow_2025.csv`, `data/maloti_snow_2026.csv`.

Verify: load each with `maloti.schemas.validate_sites` / `validate_observations(obs, 0.4)`; 20 sites; row count per year = 20 x number of MODIS days in May to September; hash into the manifest. For 2025 and 2026 report only row counts and hashes (rule 1).

### Task 2. Open-Meteo forecasts for the thesis (needs Jack's attestation)

`maloti fetch` already exists and caches with provenance sidecars. Before running it, Jack confirms the licence tier and runs `maloti attest` for the provider gates listed by `maloti status`. Then, per lead 1 to 5:

```powershell
maloti fetch --start 2024-05-01 --end 2026-09-30 --lead-days 1 --output data/weather_lead1.csv --cache cache/openmeteo
```

Verify: no `*.errors.json` entries, `validate_weather(df, "ecmwf_ifs")` passes, 20 rows per season day, grid coordinates within 0.25 degrees of the sites. Note: Open-Meteo single runs hold IFS HRES from 14 March 2024, so 2024 is covered.

### Task 3. ECMWF open-data backfill from AWS (no account)

Goal: a commercial-safe forecast record for the same sites, separate from the protocol's primary input (rule 7). Write `scripts/data/ecmwf_backfill.py`.

- Runs: 00 UTC, every day from 1 May to 30 Sep, 2023 to 2026 (2023 is a pre-study year, useful for training a commercial model later). Archive starts 18 Jan 2023.
- Steps: 0 to 144 h every 3 h (open-data steps are 3-hourly to 144 h).
- Fields (surface, `levtype` `sfc`): `tp`, `2t`, `2d`, `10u`, `10v`, and `sf`, `sd`, `ptype` where present. Verified by reading index files: June 2026 files contain `sf`, `sd`, `ptype`, `2t`, `2d`, `tp`; a June 2024 file contains `tp`, `2t`, `2d` but no `sf` or `sd`. Find the first date with `sf` and `sd` by reading one index per month and record it in `docs/DATA_NOTES.md`.
- Method: read the `.index` for each step, then fetch only the needed fields with HTTP `Range: bytes=<_offset>-<_offset+_length-1>`. Decode with `eccodes` (`pip install eccodes`; recent wheels bundle the C library) or `cfgrib`. Crop to the bounding box immediately and keep only the crop; delete the global field after hashing it (record the hash of the downloaded bytes in the manifest).
- Ensemble: do the same for `enfo` (perturbed members `pf` and control `cf`) for `tp`, `2t`, `sf` where present, 00 UTC, steps to 120 h. Check the file name pattern inside `YYYYMMDD/00z/ifs/0p25/enfo/` before coding it; do not guess.
- Resolution: 0.25 degrees for the backfill. ECMWF added a 0.1 degree product on 20 Oct 2026; check whether it is in the AWS bucket and note it.
- Throttling: the bucket returned S3 `SlowDown` (HTTP 503) to quick bursts during testing. Use one connection, at least 1 second between requests, backoff on 503, and a persistent cache keyed by URL and byte range so reruns skip finished work. Expect this to run for many hours; run per year.
- Output: `data/interim/ecmwf_oper_box_<year>.parquet` (time, step, lat, lon, field, value) and `data/interim/ecmwf_oper_sites_<year>.csv` summarised to the engine's weather columns using the same window rule as `openmeteo.summarize` (from run + 1 h to 06 UTC on the target day), with `model` set to `ecmwf_open_ifs025` so it can never be confused with the protocol input. Derive snowfall from `tp` and `2t` where `sf` is missing, and flag those rows with `snowfall_source = derived`. Humidity from `2t` and `2d`; wind from `10u` and `10v`. Units: `tp` and `sf` are metres of water equivalent accumulated from the run start; convert and difference consistently and document it.

Verify: for 20 days in 2024 (development year only), compare `ecmwf_open_ifs025` with the Open-Meteo `ecmwf_ifs` file for the same sites and leads: report mean absolute difference of `temp_mean_c` and `precip_mm`. Large differences mean a units or window bug. Record the comparison in `docs/DATA_NOTES.md`.

### Task 4. Daily ECMWF archiver (no account)

`scripts/data/ecmwf_daily.py` fetches today's 00 UTC run for the box (HRES and ensemble, plus the 0.1 degree product if available from the ECMWF portal `data.ecmwf.int`, which keeps only about the last 12 runs). Make it idempotent so Windows Task Scheduler can run it daily. Do not create the scheduled task yourself; print the exact `schtasks` command for Jack.

Verify: two consecutive runs produce one set of files and no duplicates; manifest updated.

### Task 5. VIIRS crosswalk inputs (needs Jack's Earthdata login)

- `maloti viirs-points --out data/viirs_points.csv` writes the AppEEARS point grid.
- Submit an AppEEARS point request for VNP10A1, VJ110A1 and VJ210A1 (version 2), layers `NDSI_Snow_Cover` and `Basic_QA`, 1 May to 30 Sep for 2024, 2025, 2026. Use the AppEEARS API with Jack's token from an environment variable, or give Jack the exact steps for the web form.
- `maloti viirs-aggregate --appeears <files> --product VJ110A1.002 --out data/viirs_VJ110A1_<year>.csv` per product.

Verify: AppEEARS column names match the suffixes `NDSI_Snow_Cover` and `Basic_QA` (as `viirs.py` expects; confirm on the real file); schema check passes; `maloti crosswalk` run on 2024 only. For 2025 and 2026 report only hashes and row counts.

### Task 6. ERA5-Land site series (Earth Engine, needs Jack's project)

Hourly snow depth, snowfall, 2 m temperature and total precipitation at the 20 site points, 1 May to 30 Sep, 2000 to 2026. Output `data/interim/era5land_sites.csv`. Confirm the asset id and band names on the catalog page first.

Verify: no gaps; snow depth non-negative; units recorded.

### Task 7. SAEON station data (no account)

Search the SAEON observations portal for Maloti-Drakensberg and northern Drakensberg datasets (Cathedral Peak, Mont-aux-Sources, Witsieshoek and any others). Download each dataset's CSV through its documented download link, keep the DOI, and write `data/interim/saeon_stations.csv` with station, latitude, longitude, elevation, variable, time (UTC), value, unit, DOI.

Verify: every row has a DOI; timestamps converted from UTC+2 to UTC; licence recorded as CC BY-SA 4.0.

### Task 8. Terrain cross-check (Earth Engine)

Compute the same static features from Copernicus DEM GLO-30 and compare with the NASADEM values in `data/maloti_sites.csv`. Write the comparison to `docs/DATA_NOTES.md`. Do not replace the engine's sites file; the protocol records NASADEM.

### Task 9. Closure and event table (no account)

Build `data/events/closures.csv` (commit it; it is facts with citations) with columns `date, place, kind (border_post|road|pass), status (closed|reopened), cause (snow|ice|other), source_url, source_title, retrieved_utc`. Start from the verified gov.za statement of 21 Sep 2024. Use only official statements (gov.za, Border Management Authority, SANRAL, provincial transport departments) and named news outlets, 2017 to 2026, May to October. Every row needs a working source URL that you opened.

Verify: no row without a source; dates are the closure dates, not publication dates (note when they differ).

## 7. Needs Jack

List these in the final report as they come up; do not work around them.

- NASA Earthdata login (VIIRS, AppEEARS).
- Earth Engine project and authentication (Tasks 1, 6, 8).
- Open-Meteo licence decision and `maloti attest` (Task 2).
- Copernicus Data Space account, only if Jack wants the Copernicus snow extent (dataset rank 9).
- Permission emails to SAEON/UFS ARU and Lesotho Met (drafts exist in the literature thread), SAWS disclosure form, Snow Report SA permission. You do not send these.

## 8. Definition of done

- Branch `codex/data-pipeline` pushed, with a pull request against `claude/project-thread-tkcui4` (or `main` if PR 1 has merged) that Jack reviews. Do not merge.
- `python -m pytest -q` passes, and new scripts have tests for parsing, unit conversion, the window rule and the manifest writer, using small fixtures (no network in tests).
- Every engine input that could be produced exists, passes `maloti.schemas` validation, and is listed with its SHA-256 in `data/manifests/SHA256SUMS.txt`.
- One manifest per source in `data/manifests/`; nothing under `data/raw/`, `data/interim/`, `cache/` or any secret is in git (`git status --ignored` shows them ignored).
- `docs/DATA_NOTES.md` records: what was downloaded, row counts, date coverage, gaps, the first date `sf`/`sd` appear in ECMWF open data, the ECMWF vs Open-Meteo comparison on 2024, unverified items you checked, and any proposed protocol changes.
- No sealed label was read (state this explicitly in the PR description, with the commands you ran on 2025 and 2026 files).
- A final report listing each task as done, blocked (and on what), or not attempted.
