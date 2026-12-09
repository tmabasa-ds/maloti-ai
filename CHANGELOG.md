# Changelog

## Unreleased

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
