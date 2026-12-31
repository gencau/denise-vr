# Tasks

## 1. Prepare optional RNNoise support

- [x] 1.1 Pin the Xiph source and pretrained model, document preparation on both Macs in ACOUSTICS.md and verify an ignored local build against recorded checksums. Confirm no runtime downloads or tracked binaries.
- [x] 1.2 Implement optional loading and frame processing. Test missing or incompatible libraries, checksum mismatches, PCM scaling at low levels, state isolation, cleanup on failure and operation without Silero. Verify other commands work without RNNoise.

## 2. Construct matched inputs

- [x] 2.1 Reuse validated version 1 mixtures. Test stable selection under reordered inputs, rejection of invalid sources, immutable raw input and matched conversion with a pass-through processor.
- [x] 2.2 Verify the pinned model’s delay with a native fixture and document the result. Test alignment at both boundaries and the middle, partial frames, flushing, silence, invalid samples, clipping and exact decoder lengths.
- [x] 2.3 Add three-way Turbo evaluation. Test fixed windows, unconditionally decoding quiet examples, rotated order, seed resets, warm-up exclusion, retry tracking and separate conversion, filter and synchronized decode timings with fakes.

## 3. Diagnose results privately

- [x] 3.1 Validate the three-way trial matrix. Test each comparison with conversion-only losses, stationary regressions, empty outputs, equivalent commands, conversational WER, seed variation and missing or duplicate trials.
- [x] 3.2 Add the offline CLI and atomic private report. Test reproducible case lookup, owner-only permissions, aggregate console output, cancellation, preservation of earlier reports, no generated audio files and no network, microphone or SSH access.
- [x] 3.3 Document invocation, report interpretation and deletion in ACOUSTICS.md and update AGENTS.md. Run the full offline pytest suite and check the adaptive command and live defaults remain unchanged.

## 4. Evaluate the existing recordings

- [ ] 4.1 Run one complete speech session against the six noise takes. Verify 22 clips, 66 mixtures, 330 matched triples and 990 scored decodes. Check signal levels, alignment, timings, report privacy and source integrity.
- [ ] 4.2 Run all three sessions after verifying the pilot. Check the original selection fingerprint, 66 clips, 198 mixtures, 990 triples and 2,970 scored decodes. Report aggregate gains and losses against both controls, WER, empty results, variation, stationary regressions and processing costs by language and pace. Record the limits of synthetic evidence for the subsequent dictionary and stationary trials.
