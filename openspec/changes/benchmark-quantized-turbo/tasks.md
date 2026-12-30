# Tasks

## 1. Prepare the local candidate

- [ ] 1.1 Extract Turbo-only checkpoint validation and pin the source config digest. Test valid Turbo alone, wrong config and damaged weights, and rerun the existing model checks.
- [ ] 1.2 Add offline `benchmark prepare-turbo` with staged MLX conversion, manifest, reload and layer verification. Test incorrect precision, missing layers, interrupted conversion, safe reruns and preservation of FP16 files with offline fixtures.
- [ ] 1.3 Document the Studio TOML selection and preparation command. Verify the settings parser resolves the documented model path and the CLI help matches the instructions.

## 2. Replay the paired trials

- [ ] 2.1 Allow an explicit comparison roster and validate loaded precision. Test that a simulated session schedules 20 separate workers with identical inputs and hints per pair, rotating order, unscored warm-ups and five seed resets per configuration.
- [ ] 2.2 Validate all trial and prompt pairs before scoring. Test 440 complete observations, missing and duplicate evidence, worker failures and unchanged original benchmark counts.

## 3. Report results privately

- [ ] 3.1 Compute paired exact and equivalent gains and losses by spoken language and mode. Test offsetting changes, homophones, blank outputs and the distinction between repeated outcomes and unique clips.
- [ ] 3.2 Add `benchmark turbo SESSION` with versioned private reports and aggregate console summaries. Verify resource units, latency percentiles, retry counts, stability, provenance, failure handling and transcript privacy with fixture runs.
- [ ] 3.3 Document the three session commands and interpretation of automatic and fixed-language results. Check the examples against CLI help and run `uv run --offline pytest` including checks for unchanged live and legacy workflows.

## 4. Verify on the Studio

- [ ] 4.1 Prepare the candidate on the M4 Studio and compare owner-01, owner-02 and owner-03 there. Confirm each report identifies the Studio, the same verified model pair and 22 unique clips with 440 scored observations.
- [ ] 4.2 Share an aggregate comparison per session covering bilingual command losses and gains, WER, median and p95 command latency, peak MLX allocation and weight size. Verify that FP16 remains selected and no private evidence enters Git.
