# Tasks

## 1. Select reusable noise evidence

- [x] 1.1 Document the three-condition pilot in ACOUSTICS.md using the current owner-led recorder. Check the examples against the argument parser without starting capture. Include consent, interruption, turns at both walking paces, uncertain labels, individual session names and the existing unlabeled reference.
- [x] 1.2 Add offline source selection using the existing private session reader. Test both manifest versions, mixed speech and noise, missing noise, corrupt and non-private evidence, conflicting motion labels and duplicate recordings. Verify no input, SSH, network or model calls.
- [x] 1.3 Support one optional interval per take. Test whole-take defaults, sample rounding, invalid and duplicate ranges, a seven-second walking section that includes a turn, and byte-for-byte preservation of source files.

## 2. Compare conditions

- [x] 2.1 Compute raw levels, clipping, delivery gaps and grouped coverage. Verify partial sessions, separate backgrounds, unknown pace, original and selected durations and quality flags with fixtures.
- [x] 2.2 Add versioned band power measurements on resampled audio. Test known tones, band edges, equal weighting across seconds, an isolated full-scale transient, quiet material, zero power and incomplete seconds. Document units and differences from the exploratory report.
- [x] 2.3 Measure the rhythm of noise levels within takes. Test a fixed carrier with two different modulation rates, changes of pace, silence and insufficient duration. Verify no cross-take windows or inferred speed labels. Document the limits of interpreting repeated peaks.

## 3. Publish and reuse the library

- [x] 3.1 Add the private report and canonical selection fingerprint. Test reordered inputs and relocated sessions, changes in labels and ranges, fresh owner-only output, unchanged originals and no new report after validation failure.
- [x] 3.2 Expose acoustic noise-profile and document complete and partial examples, report retention and reuse on both Macs. Exercise the CLI on fixtures and confirm aggregate-only console output. Run the full offline pytest suite.
- [x] 3.3 Run the offline command against the original walking-1m session with the unknown label. Verify four takes, 60 seconds, the full-scale event in take 2, stable fingerprints and no labeled coverage credited.

## 4. Evaluate the pilot

- [ ] 4.1 In separately authorized owner sessions, collect or reuse two 15-second takes each of stationary, slow walking and fast walking. Keep natural turns in both walking conditions. Check the six accepted takes, 90 seconds of source audio, room, surface, typical pace and usable intervals with the owner. Keep partial coverage explicit.
- [ ] 4.2 Compare slow and fast walking against the stationary baseline and each other. Keep the original minute at unknown pace separate. Deliver an aggregate summary of level, spectrum, rhythm, quality and missing coverage. Verify repeatability on the same selected samples before recommending a suppression experiment.
