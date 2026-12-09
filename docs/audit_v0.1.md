# Maloti AI v0.1 audit and v0.1.1 patch

Date: 4 December 2026. Scope: scientific and engineering review of `Maloti-AI-Research-v0.1.zip`, then the fixes that can be made without live data access. Nothing here is a real result. No live service was called, no Earth Engine export was run, and no message was sent to anyone.

## Verdict

The v0.1 plumbing is careful. The experiment as designed could still produce a misleading "terrain helps" result, mainly because 20 fixed sites let terrain features act as site identifiers, and because the test season is almost entirely a different forecast model cycle from the training seasons. Both are now instrumented (controls, unseen-site check, cycle split). The cycle problem also needs a design decision from you (see F4).

## What was run

- Unzipped into a separate directory, read every file, ran the 5 original tests (pass) and the synthetic demo. The demo reproduces the shipped `validation/` numbers exactly (selected `terrain_logistic`, Brier skill 0.0448).
- Ran two probes against the unmodified code (below) and checked the provider and Earth Engine documentation pages the pipeline depends on.
- Patched, then ran 24 tests (5 original, 19 new) with deprecation warnings treated as errors. Three deliberate regressions were introduced one at a time (spatial check sees the test year, early stopping back on, partial retrieval writes the final CSV); each was caught by exactly one test.
- Dependency check in clean environments: `numpy` 2.5 with `pandas` 2.3 works but emits about 16,000 deprecation warnings; `numpy` below 2.5 is clean; `pandas` 3 passes with one deprecation, now fixed.

## What is sound

- Cloud and unusable pixels are masked, not labelled snow-free, and the 70% validity rule is applied before labelling.
- Forecast window is checked hour by hour with no imputation. Duplicate hours, missing hours, wrong run time, wrong model and unexpected units are all rejected.
- The two-day lag is an exact calendar lag, not a row shift. A test now proves it.
- Model selection uses only 2025. Probe A shuffled all 2026 labels and the selected model and every validation score were unchanged. This is now a permanent test.
- The Earth Engine script reads correctly against the catalogue: the QA bands exist, values above 100 (cloud 250, water 237, missing 200 and so on) are excluded by the range test, `unmask(0)` correctly turns masked pixels into "not valid", and the output column names match the CSV selectors. Not executed.

## Findings

Severity is my judgement. "Evidence" says how I know.

| ID | Severity | Finding | Evidence | Status |
|---|---|---|---|---|
| F1 | High | Terrain features can act as site identifiers. With 20 sites, elevation, slope and aspect take 20 distinct values, so a flexible model can learn each site's base rate and look "terrain-aware". v0.1 had no control for this. | Probe B: synthetic truth with random site effects and no terrain effect. Terrain boosting scored Brier skill +0.128 over the calibrated raw baseline (interval +0.084 to +0.172). A site-intercept control scored +0.155. On unseen sites, terrain logistic scored -0.030 and boosting -0.056. | Control `weather_site_effects` and leave-site-and-season-out check `spatial_cv.csv` added. Decision rule proposed in protocol amendment 3. |
| F2 | High | Only days with at least 70% clear pixels are scored. Storm days are often cloudy, so the scored sample may be mostly snow that persists after clear skies, not new snowfall. Unquantified in v0.1. | Reasoning from the label definition. The synthetic generator makes cloud independent of snow, so the demo cannot show this. | `audit_by_forecast_snowfall.csv` and site, elevation and month tables added. Needs real data to read. |
| F3 | High | Provider contract is unverified. The Open-Meteo page does not confirm that `snow_depth` and `snowfall` exist for `ecmwf_ifs`, does not define the hourly accumulation (the 30-hour snowfall sum assumes preceding-hour totals), lists both an IFS 9 km and an IFS 0.25 degree product without saying which `ecmwf_ifs` is, and says nothing about elevation downscaling. The Earth Engine page does not state whether the image timestamp is the UTC acquisition day. | Documentation pages fetched today. | Gates added to the README. Fetch now stores the API elevation and a provenance sidecar (URL, parameters, retrieval time, response hash). Verified only by the smoke test, which has not been run. |
| F4 | High | The model cycle changes inside the test season. The provider documents 49R1 hindcasts for the archive and 50R1 for runs from 12 May 2026 06 UTC. Training years are therefore 49R1, and the 2026 test season is about 91% 50R1 (runs from 13 May; in the synthetic data 939 of 1,011 test rows). The headline test result mixes post-processing skill with the effect of a model upgrade, and the 49R1 part of 2026 is too small to score separately. | Protocol dates plus counting. | Results are now reported split by assumed cycle. The design choice is yours (options below). |
| F5 | Medium | Choosing between two terrain models on one validation season is a researcher degree of freedom, and only the winner was reported. | Code reading. | Both candidates and both controls are reported with intervals. Headline contrast to be pre-specified (amendment 4). |
| F6 | Medium | Observation rows with no forecast row were silently dropped, and a failed fetch still wrote a partial CSV under the final name. | Code reading; now tests. | Run stops above 1% missing. Incomplete fetch writes `.partial.csv` only. |
| F7 | Medium | Gradient boosting used the default early stopping. Above 10,000 training rows it switches on with a random by-row validation split, which leaks correlated site-days. Current training sizes are below that, so it is a latent risk. | Library default behaviour; test pins the setting. | `early_stopping=False`. |
| F8 | Low | Bootstrap used 500 draws and an interval on the Brier difference while the headline is a skill score. One block length only. | Code reading. | 2000 draws, intervals on both, 3-day and 14-day sensitivity. |
| F9 | Low | Loose version pins produced thousands of warnings. `Series.dt.dayofyear` is deprecated in pandas 3. | Run output. | `numpy` below 2.5, lockfile, `day_of_year`. |
| F10 | Low | `prepare` modified the caller's data frames. A timezone-aware `run_utc` string would crash the issue-time check. | Code reading. | Fixed, with a test. |
| F11 | Low | "Constrained" boosting means small trees only. There are no monotonic constraints. | Code reading. | Unchanged. Wording in the protocol could say "capacity-limited". |
| F12 | Low | Five tests, one of them trivial, covered none of: thresholds, lag, selection leakage, retrieval contract, weak spots above. | Test file. | 19 tests added. |
| F13 | Info | The synthetic generator puts terrain into the truth, so its 4.5% skill is by construction, and cloud is independent of storms. It validates plumbing only, which the README already says. | Generator code. | No change. Keep treating `validation/` as plumbing evidence. |
| F14 | Info | `NDSI > 0` is a weak snow threshold. The product's own low-NDSI screen helps, but the protocol's promised sensitivity thresholds are not implemented. The solar-zenith flag is unused. Terra only. | Catalogue page; script reading. | Not changed. Needs real exports to do sensibly. |

### F4 options (your decision, before anything is frozen)

- **A.** Primary test is 2025 (49R1), trained on 2024 (49R1) with the unseen-site check for tuning. 2026 becomes a model-upgrade robustness test. Cleanest scientifically, one fewer holdout season for selection.
- **B.** Keep 2024 train, 2025 validation, 2026 test, and report the shift as a caveat. Simplest, but a negative or positive result cannot be cleanly attributed.
- **C.** Keep B and add a 2027 prospective winter as the clean test, as the protocol already plans.

I lean towards A, then C for 2027. This changes the protocol, so I have not changed the code split.

## What changed in the repo

- `maloti.py`: site-effects control; early stopping off; unseen-site check; cycle labels and split; Brier skill intervals, 2000 draws, block sensitivity; forecast coverage gate; partial-retrieval handling; units check for all variables; API elevation and provenance sidecar; audit tables; run manifest with input hashes; no input mutation.
- `tests/test_protocol_gates.py`: 19 new tests, including a retrieval contract test using a recorded-style fixture (not a real recording).
- `plot_results.py`, `README.md`, `docs/research_protocol.md`, `requirements.txt`, `requirements-lock.txt`, `validation/` regenerated from the patched code.

## What I could not do, and what I need from you

1. **Live forecast retrieval.** Not run. The README asks you to confirm provider terms first, and a free non-commercial tier may not cover a project with commercial ambitions. Tell me which tier you intend and say go, and I will run one site-day, or run `maloti.py fetch --start 2024-06-01 --end 2024-06-01 --output data/smoke_forecast.csv` yourself and send me the cache JSON and `.meta.json`.
2. **Earth Engine.** Needs your authorised project. Paste `earth_engine/export_snow.js` into the Code Editor, change the three season ranges to a two-week winter 2024 window (for example 1 to 14 July), run the four exports, and send me the CSVs. Then compare one known snow day with independent imagery.
3. **F4 choice** (A, B or C) and approval of the nine protocol amendments, then a tagged commit.

## Shortest credible path to the first real-data result

1. Approve amendments and pick F4. 2. Smoke fetch and two-week Earth Engine sample, and read both against the gates. 3. Full exports and season downloads. 4. Run `train` once, read `coverage.csv` and the audit tables before any metric, and write down what they show. 5. Freeze, then open the test season once. 6. Report all of it, including the site-effects contrast and the unseen-site result, whichever way they fall.

A negative result here is useful. "Terrain features mostly encode site climatology at this sample size" is a publishable-quality finding for a masters proposal if it is honestly documented.
