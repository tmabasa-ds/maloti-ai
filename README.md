# Maloti AI research

Maloti AI gives the chance of snow lying on the ground tomorrow morning at 97 sites in the Maloti-Drakensberg of Lesotho and South Africa. It combines the weather forecast, satellite images and the shape of the land.

A research project by Tiyani Mabasa.

See it live: [maloti.akilitech.co.za](https://maloti.akilitech.co.za)

## Results

**The model passed its blind test.** The model, the rules and the pass mark were frozen and publicly logged on 29 December 2026. Then the winters of 2025 and 2026 were opened and scored once. For snow on the ground, judged by the Sentinel-2 satellite:

| Compared with | Less forecast error | 95% range |
|---|---|---|
| NOAA's forecast, taught the terrain | 54% | 36 to 65% |
| ECMWF's forecast, taught the terrain | 44% | 24 to 56% |
| Satellite images alone | 38% | 25 to 50% |

- On our own satellite snow record the model was ahead of NOAA's forecast with the terrain in all 26 winters.
- When it gave snow a chance of 50% or more, snow was there 84% of the time, and it found 90% of the snowy mornings. NOAA's forecast with the terrain found 49%.
- At sites left out of training it made 57% less error than NOAA's forecast with the terrain, on our own snow record (winters 2021 to 2024).
- Its snow reader finds 65% of the snowy mornings Landsat sees. NASA's daily snow map finds 14%.

Much of the lead comes from adding satellite images, which the two forecasts do not use. The scores are for snow on the ground, not for how much snow falls. Rules and full results: `docs/BLIND_TEST.md` and `docs/BLIND_TEST_RESULTS.md`. Earlier winters: `docs/HOSTILE_REVIEW.md`, `docs/ECMWF_RIVAL_RESULTS.md` and `docs/ROUND_7_RESULTS.md`.

## The live run

Every afternoon a GitHub workflow makes tomorrow's chances, with NOAA's and ECMWF's beside them, and logs them in a public record before the snow is seen. Scoring runs from 1 May to 30 September 2027. The rules are in `docs/LIVE_2027_DESIGN.md` and the daily files are on the branch `live`.

## The snow map

`/map/` on the site shows the chance of snow over the whole range in 500 m squares, beside what Sentinel-2 saw, on 17 mornings of 2025 and 2026. At 3,158 places at least 6 km from every site the model found 86% of the snowy mornings and was right 91% of the time when it gave 50% or more. On the 500 m squares it found 79% of the white ground and was right 91% of the time. Those winters had been used before. Rules and results: `docs/SNOW_MAP_DESIGN.md`, `docs/SNOW_MAP_RESULTS.md`, `docs/SNOW_MAP_2_DESIGN.md` and `docs/SNOW_MAP_2_RESULTS.md`. Code: `scripts/map/`.

## The original study engine

The sections from here to the layout describe the `maloti` command line engine built for the first study plan. The current model, its blind test and the live run are described above.

### How the study is protected

- The test seasons sit behind a lock (protocol, code and input file fingerprints) and a ledger. A stage opens once.
- Provider assumptions, such as licence and accumulation window, are checked by a person before the lock.
- The sealed-test engine needs three checks to pass: beat the raw forecast, beat weather only, and beat weather only at sites the model never saw. It is tested on synthetic worlds with and without a real terrain effect.

### Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
```

### Try the whole pipeline on synthetic data

```powershell
maloti demo --out demo_run
```

Open `demo_run\runs\record\report.html`. It is one static page with no scripts and no network requests.

### Real run, in order

1. Export two weeks of MOD10A1 summaries with `earth_engine/export_snow.js`, then fetch matching forecasts with `maloti fetch` after you have confirmed the Open-Meteo licence tier. Fetch once per lead time, one file each: `maloti fetch --lead-days 1 ...`, then `--lead-days 2` to `5` for the secondary endpoints, and pass every file to `--weather`.
2. `maloti dev --obs data/maloti_snow_2024.csv ... --weather data/weather_2024.csv ...` runs the audit and development analysis. It never scores a sealed season.
3. Check the provider contract by hand, then record each gate: `maloti attest licence_confirmed yes --note "..."`. Repeat for each key shown by `maloti status`.
4. `maloti freeze` writes `protocol.lock.json`.
5. `maloti test --stage primary`, then `maloti test --stage model_upgrade`.
6. `maloti report` builds the research record.

### After MODIS: the VIIRS label
Terra, which carries one of the two MODIS instruments, stopped making new observations in December 2026, so the label for the 2027 season comes from VIIRS, if the protocol's handover rule is met. Earth Engine does not carry the VIIRS snow product, so the route is NASA AppEEARS:

1. `maloti viirs-points` writes a point grid covering each site's 3 km buffer at the 375 m VIIRS spacing. Submit it to AppEEARS as a point sample for the VIIRS daily snow cover product (VJ110A1 or VNP10A1, version 2), layers NDSI_Snow_Cover and Basic_QA.
2. `maloti viirs-aggregate --appeears <AppEEARS csv> --product VJ110A1.002 --out data/viirs_snow_2024.csv` builds the same observation table the MODIS export produces.
3. `maloti crosswalk --modis data/maloti_snow_*.csv --viirs data/viirs_snow_*.csv` checks the handover rule. Seasons whose test stage has not been opened are reported as sealed and not read.

Run `maloti status` at any point.

### Website
`web/` is a static Next.js site that presents the research record (installable as a phone app). It reads the engine's `record.json` and recomputes nothing. See `web/README.md` to run, deploy and share it.

### Exit codes and errors
`0` success. `1` an error you can usually fix (missing file, bad input), shown as one line; add `--debug` before the command for the full traceback. `2` stopped by a protocol gate (lock, ledger, attestations). `130` interrupted; `maloti fetch` can be rerun and reuses cached responses. Network calls retry rate limits and server errors with backoff before giving up.

## Layout

- `protocol/protocol.json` is the hashed pre-analysis plan. Editing it after freezing breaks the lock on purpose.
- `src/maloti/` is the package. See docs/ARCHITECTURE.md.
- `docs/DECISIONS.md` records the design choices and why.
- `docs/protocol.md` is the first study plan in plain language.
- `docs/README.md` lists every experiment, with its rules and results.

## Development
```powershell
ruff check .
pytest -q
```
The suite includes golden-number checks against the v0.1.1 synthetic metrics and tests that fail if a sealed test season is scored early. If you change a threshold, a model setting or the protocol, expect those tests to say so on purpose.

CI runs lint and tests on Linux and Windows for Python 3.11 to 3.13.

## What counts as a result
For this engine, only the report from a frozen, attested run on real data, with every stage opened once. Anything produced with `maloti demo` is marked synthetic in the page, in `record.json` and in the lock, and checks the software only.
