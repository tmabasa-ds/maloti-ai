# Architecture

Single Python package, no server, no database. Files on disk are the record.

| Module | Job |
| --- | --- |
| protocol.py | Loads and validates protocol/protocol.json, hashes it, exposes stages |
| schemas.py | Contract checks on sites, observations and weather tables |
| dataset.py | Labels, exact calendar lag, season terms, IFS cycle labels, weather coverage |
| models.py | Six models built from protocol hyperparameters |
| evaluation.py | Scoring, paired block bootstrap, unseen-site and development blocked CV |
| experiment.py | Development analysis and one stage run |
| verdict.py | The decision rule, applied mechanically |
| vault.py | Attestations, lock, ledger, one-time stage opening |
| providers/openmeteo.py | Fixed-run forecast retrieval with provenance sidecars |
| audit.py | Label-safe coverage tables |
| report.py | Static HTML research record and record.json |
| cli.py | The `maloti` command |

Flow: `dev` writes runs/record/development.json and audit CSVs. `freeze` writes protocol.lock.json. `test` verifies the lock, appends to vault/ledger.jsonl, scores one stage and writes stage_<name>.json plus predictions. `report` reads those files.

Equivalence: on synthetic data the primary stage reproduces the v0.1.1 validation metrics and the model_upgrade stage reproduces the v0.1.1 test metrics to 1e-9 (tests/test_golden_and_design.py).
