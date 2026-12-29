# Maloti AI research

An independent, local-first research project. First question: does terrain-aware post-processing improve next-day snow-cover prediction in the Maloti-Drakensberg beyond what a weather forecast already tells us?

Version 0.2.0. Status: scored on 24 development winters (`docs/ROUND_7_RESULTS.md`, judged harder in `docs/HOSTILE_REVIEW.md`). The blind test on 2025 and 2026 has not been run and the plan is not locked, so nothing here is a confirmed result. `maloti demo` uses synthetic data and labels it as such.

## What this repository is built to prevent

The v0.1 audit (docs/audit_v0.1.md) found that terrain columns can act as site identifiers and look like skill. This version is designed so that cannot pass quietly:

- The test seasons are sealed behind a lock (protocol hash, code hash, input file hashes) and a ledger. A stage opens once; looking again is recorded as not a clean holdout.
- Provider assumptions (licence, snow fields, accumulation window, model id, MODIS timing) must be verified by a person and attested before freezing.
- The verdict needs three checks to pass: beat the raw forecast, beat weather only, and beat weather only at sites the model never saw. A synthetic world with site offsets and no terrain effect is tested not to pass; a world with a real terrain effect is tested to pass.
- The development audit only counts events in development years.

## Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
```

## Try the whole pipeline on synthetic data

```powershell
maloti demo --out demo_run
```

Open `demo_run\runs\record\report.html`. It is one static page with no scripts and no network requests.

## Real run, in order

1. Export two weeks of MOD10A1 summaries with `earth_engine/export_snow.js`, then fetch matching forecasts with `maloti fetch` after you have confirmed the Open-Meteo licence tier. Fetch once per lead time, one file each: `maloti fetch --lead-days 1 ...`, then `--lead-days 2` to `5` for the secondary endpoints, and pass every file to `--weather`.
2. `maloti dev --obs data/maloti_snow_2024.csv ... --weather data/weather_2024.csv ...` runs the audit and development analysis. It never scores a sealed season.
3. Check the provider contract by hand, then record each gate: `maloti attest licence_confirmed yes --note "..."`. Repeat for each key shown by `maloti status`.
4. `maloti freeze` writes `protocol.lock.json`.
5. `maloti test --stage primary`, then `maloti test --stage model_upgrade`.
6. `maloti report` builds the research record.

## After MODIS: the VIIRS label
MODIS is being switched off from late 2026, so the label for the 2027 season comes from VIIRS, if the protocol's handover rule is met. Earth Engine does not carry the VIIRS snow product, so the route is NASA AppEEARS:

1. `maloti viirs-points` writes a point grid covering each site's 3 km buffer at the 375 m VIIRS spacing. Submit it to AppEEARS as a point sample for the VIIRS daily snow cover product (VJ110A1 or VNP10A1, version 2), layers NDSI_Snow_Cover and Basic_QA.
2. `maloti viirs-aggregate --appeears <AppEEARS csv> --product VJ110A1.002 --out data/viirs_snow_2024.csv` builds the same observation table the MODIS export produces.
3. `maloti crosswalk --modis data/maloti_snow_*.csv --viirs data/viirs_snow_*.csv` checks the handover rule. Seasons whose test stage has not been opened are reported as sealed and not read.

Run `maloti status` at any point.

## Website
`web/` is a static Next.js site that presents the research record (installable as a phone app). It reads the engine's `record.json` and recomputes nothing. See `web/README.md` to run, deploy and share it.

## Exit codes and errors
`0` success. `1` an error you can usually fix (missing file, bad input), shown as one line; add `--debug` before the command for the full traceback. `2` stopped by a protocol gate (lock, ledger, attestations). `130` interrupted; `maloti fetch` can be rerun and reuses cached responses. Network calls retry rate limits and server errors with backoff before giving up.

## Layout

- `protocol/protocol.json` is the hashed pre-analysis plan. Editing it after freezing breaks the lock on purpose.
- `src/maloti/` is the package. See docs/ARCHITECTURE.md.
- `docs/DECISIONS.md` records the design choices and why.
- `docs/protocol.md` is the plan in plain language.

## Development
```powershell
ruff check .
pytest -q
```
The suite includes golden-number checks against the v0.1.1 synthetic metrics and tests that fail if a sealed test season is scored early. If you change a threshold, a model setting or the protocol, expect those tests to say so on purpose.

CI runs lint and tests on Linux and Windows for Python 3.11 to 3.13.

## What counts as a result
Only the report from a frozen, attested run on real data, with every stage opened once. Anything produced with `maloti demo` is marked synthetic in the page, in `record.json` and in the lock, and checks the software only.
