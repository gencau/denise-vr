# Tasks

## 1. Isolate microphone access and diagnostics

- [x] 1.1 Document the owner-initiated audio exception in AGENTS.md, OpenSpec context and the field guide. Verify that routine tests, local commands and replay still prohibit robot access and that the application has no movement or configuration path.
- [x] 1.2 Add the explicit acoustic target and fixed SSH capture invocation. Test argument validation, strict host checking, failed authentication, missing capture utility and busy device with a fake process. Assert no discovery, fallback or service changes.
- [x] 1.3 Implement PCM framing and bounded cleanup. Test split reads, multiple blocks per read, truncated input, stalls, stderr, overrun, early exit and cancellation. Assert the child exits and unfinished audio is discarded.
- [x] 1.4 Add and document the bounded acoustic check. Verify duration, RMS, peak, clipping and gap counts with synthetic signals and distinguish a silent input from no data without writing files.

## 2. Transcribe the remote stream

- [x] 2.1 Add acoustic listening with preflight validation of the prepared FP16 Turbo checkpoint. Test that missing or invalid weights prevent SSH startup and that no other model is loaded.
- [x] 2.2 Route complete blocks through the existing detector and resampler. Test bilingual output order, continuous noise, queue pressure, disconnect and Ctrl-C with fake streams and decoders. Confirm no audio or transcript files are created.
- [x] 2.3 Document Studio setup, readiness, interruption and troubleshooting. Check CLI help against the guide and run the existing local transcription tests without network access.

## 3. Collect private acoustic data

- [x] 3.1 Add an owner-led recorder for noise and prompted takes with timed recognition. Test explicit start, acceptance, rejection, capture faults, silent noise samples and retention of pre-speech and trailing audio with fixtures.
- [x] 3.2 Add versioned condition metadata, checksums and block and transcript timings in owner-only storage. Test resume, incomplete takes, duplicate IDs, invalid paths and protection of prior sessions.
- [x] 3.3 Provide offline marking of speech boundaries and document the field protocol, consent, retention and deletion. Verify that annotations are range-checked, can be corrected without modifying audio and cover the 22 existing prompts.

## 4. Evaluate identical takes offline

- [x] 4.1 Add replay of marked intervals and automatic segmentation with the same decoder settings. Test missed, split, capped, unfinished and out-of-window detections, blank results, French equivalents and prompt-independent decoding.
- [x] 4.2 Measure noise spectra, estimated SNR and false triggers and transcripts per minute. Verify a synthetic tone, known signal and noise powers, unequal durations, zero noise and invalid estimates.
- [x] 4.3 Produce private reports and aggregate summaries by condition and language. Verify denominators, model and session identities, missing data, transcript privacy, failure on corrupt input and separation of receiver latency from offline decode time with a fake clock.
- [x] 4.4 Document metric interpretation and the matched 1 m comparison. Run `uv run --offline pytest` and verify all existing benchmarks and the new replay work without SSH or microphone access using fixtures.

## 5. Validate with the owner on the Studio

- [ ] 5.1 In a separately authorized stationary session, verify microphone availability, response to speech, clean capture release and bilingual live output. Stop on contention or abnormal behavior. Confirm the check and listener save no recordings.
- [ ] 5.2 With explicit recording participation, collect stationary noise and a short 1 m pilot, then replay offline. Verify aligned speech intervals, plausible levels, detection counts and timing evidence before collecting the full set.
- [ ] 5.3 Collect the stationary distance and background conditions and, only when the owner independently operates Denise, walking noise and speech. Check recorded conditions, actual durations, deviations and paired prompt coverage. Leave unobserved conditions pending.
- [ ] 5.4 Review aggregate stationary versus walking results at 1 m with the owner. Verify that the report distinguishes capture problems, false activations, detector misses and transcription errors and states any missing evidence before recommending filters.
