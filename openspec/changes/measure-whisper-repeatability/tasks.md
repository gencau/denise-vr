# Tasks

## 1. Controlled replay

- [x] 1.1 Add `benchmark repeat SESSION` and document the five-seed protocol. Verify CLI help and retain the existing single-run tests and report format.
- [x] 1.2 Pass explicit seeds into fresh workers, rotating configuration order between repetitions. With fake workers, verify 30 combinations, paired seeds, reset after warm-up, identical waveforms and language hints, and 660 scored outputs for 22 recordings.
- [x] 1.3 Observe actual decoding calls in repeat workers only. Test multiple windows, failed retries, empty and suppressed outputs, counter reset, restoration on error, missing instrumentation and warm-up exclusion. Verify observation against the installed MLX decoder on one local clip.

## 2. Scoring and reporting

- [x] 2.1 Freeze and version the three French phrase equivalents in the design. Test all approved phrases, opposite answers, extra words, blank results, English and conversation exclusions, and unchanged WER and exact scores.
- [x] 2.2 Compute per-seed scores, means, sample deviations, agreement, retry frequency, median and nearest-rank p95. Verify with hand-calculated fixtures including stable mistakes, spelling variation, zero retries and separate command timings.
- [x] 2.3 Publish a private experiment report and aggregate console summary. Test row identities, metadata, distinct session fingerprints, missing or duplicate observations, worker failure and preservation of older reports. Run `uv run --offline pytest` with hardware and network guards.
- [x] 2.4 Document how to interpret the metrics and compare owner-01 with two later voluntary recording sessions. Check the documented CLI examples and clarify that the initial homophone list was derived from owner-01.

## 3. Verify on the existing dataset

- [x] 3.1 Run `uv run --offline denise-vr benchmark repeat owner-01`. Verify 30 complete trials, 660 scored rows, 22 unique clip IDs, retry observations, identical dataset and model fingerprints, and no changes to earlier reports or live settings.
- [x] 3.2 Record aggregate results and reassess the model recommendation using exact and equivalent accuracy, stability and command latency. Report whether sampling actually occurred, distinguish repeatability from speaker variability and verify that no private files entered Git.
