# Tasks

## 1. Prepare Silero locally

- [x] 1.1 Add the optional ONNX Runtime dependency and update the uv lockfile. Document model preparation and checksum verification in ACOUSTICS.md. Confirm both the minimal RMS installation and the prepared Silero installation work offline.
- [x] 1.2 Implement local model verification, CPU inference and state reset. Use fixtures for missing dependencies, damaged weights and incompatible model inputs. Verify that errors occur before SSH starts and never trigger downloads or fallback.

## 2. Stream and segment speech

- [x] 2.1 Adapt the existing acoustic RMS detector to emit source intervals and status. Verify identical baseline boundaries, pre-roll, cap and pause behavior with the existing offline tests.
- [x] 2.2 Add continuous 48 to 16 kHz resampling and Silero framing. Test sample alignment, filter delay, leftover samples, model context and state reset with impulses, irregular batches and long streams.
- [x] 2.3 Implement probability-based speech boundaries. Use scripted probabilities to verify short-burst rejection, quiet commands, release pauses, bounded history, nonoverlapping caps, unfinished tails and cancellation.
- [x] 2.4 Expose detector selection on acoustic check and listen. Document the CLI defaults and threshold rules. Verify diagnostics need no Whisper, rejected noise never reaches the decoder and simulated capture retains shared SSH and buffer settings.

## 3. Record and replay identical audio

- [x] 3.1 Add recorder selection and versioned metadata. Test accepted PCM byte preservation, discarded takes, legacy RMS defaults, compatible resume, refusal of mixed settings and annotation without a model.
- [x] 3.2 Use the streaming detector for offline replay with an optional override. Verify identical boundaries for live and replay fixtures, unchanged dataset fingerprints, complete detector resets and zero device or network access.
- [x] 3.3 Report both detector configurations, capped and unfinished phrases, noise rates, missed or split speech, per-language command scores and WER. Test missing annotations, empty output, private reports, aggregate console output and correct attribution of live and offline timings.
- [x] 3.4 Document paired replay and the owner-led 1 m protocol. Check CLI examples and run `uv run --offline pytest` to verify the existing Mac microphone and benchmark workflows alongside both acoustic detector paths.

## 4. Evaluate the candidate

- [x] 4.1 Replay the four verified walking-only takes from private storage with both detectors. Confirm identical audio and 60 seconds of coverage, retain the transient in take 2 and compare false triggers, caps and nonempty outputs against the original four false transcripts.
- [ ] 4.2 In separately authorized owner sessions, collect or reuse matched stationary and walking recordings through Denise at 1 m. Verify speaker, prompt coverage, conditions and independent speech marks. The owner operates Denise separately.
- [ ] 4.3 Compare the same bilingual takes with both detectors and check actual Studio receiver timings in owner-led live trials. Deliver aggregate results with lost and gained commands, misses, fragments, WER, median and p95 latency and any gaps in coverage. Confirm that the default remains RMS pending owner review.
