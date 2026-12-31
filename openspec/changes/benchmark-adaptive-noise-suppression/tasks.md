# Tasks

## 1. Prepare reproducible inputs

- [x] 1.1 Add offline selection of validated speech sessions and stationary, slow and fast noise sessions. Test both acoustic manifest versions, motion and background checks, duplicates, missing prompts, silent or clipped noise and source integrity. Confirm that no network, SSH or microphone is opened.
- [x] 1.2 Implement the versioned in-memory mixing schedule. Verify across both languages that both takes are used, turns are retained, the first three seconds are excluded, the same speech gain applies across conditions and no audio is looped. Test clipping, nonfinite values, insufficient material and measured SNR with known signals.
- [x] 1.3 Record canonical source and mixture identities. Test reordered inputs, changed source content, stable offsets and unchanged evidence. Document level assumptions, source reuse and synthetic limitations in ACOUSTICS.md.

## 2. Evaluate one adaptive filter

- [x] 2.1 Connect the verified local Silero model to the unfiltered mixture. Test missing assets, frame alignment, context resets, probability boundaries, uncertainty, speech freezes and restart after a quiet pause with scripted probabilities.
- [x] 2.2 Implement bounded spectral attenuation and normalized overlap-add reconstruction. Verify unity gain, silence, impulses at both boundaries, short tails, finite values, gain bounds, exact length, no source mutation and isolation between examples. Check that a stationary noise fixture is attenuated after initialization.
- [x] 2.3 Expose filter settings, update counts, inactivity and timing in the benchmark results. Document the algorithm and verify the no-estimate path preserves input and still reaches both decoders.

## 3. Compare and report recognition

- [x] 3.1 Add paired FP16 Turbo evaluation using automatic language selection, the existing decode options and seeds 42–46. Test matched seed resets, fixed boundaries, reversed arm order, warm-up exclusion, retry observation and separate filter and decoder timings with fakes.
- [x] 3.2 Score each pair by session, language and condition using existing equivalents and WER. Test gains, losses, empty outputs, conversational prompts, variation across seeds, unique utterance counts, stationary regression flags and missing or duplicate trial rejection.
- [x] 3.3 Add the benchmark suppression CLI, private atomic JSON reports and aggregate output. Document preparation, invocation, timing interpretation and retention. Test cancellation, missing models, permissions, preserved earlier reports, no audio exports and unchanged live defaults. Run the full offline pytest suite.

## 4. Run the synthetic pilot

- [x] 4.1 Run a single complete speech session against the six validated motor noise takes. Check 22 unique clips, 66 mixtures, 330 paired trials, actual SNR ranges, filter activity, unchanged inputs and private output before the larger run.
- [x] 4.2 Evaluate all three speech sessions with fixed settings. Verify 66 unique clips, 198 mixtures and 990 paired trials. Deliver aggregate bilingual gains and losses, WER, seed variation, stationary regressions and timing by condition. Identify limits on the evidence and recommend whether a separate real-microphone comparison is warranted.
