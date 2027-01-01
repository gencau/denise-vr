# Tasks

## 1. Verify the microphone-side behavior offline

- [ ] 1.1 Add a Python replay path with scripted trigger and speech intervals and an in-memory receiver. Test that untriggered speech sends zero bytes while the continuous baseline counts 96,000 bytes per second.
- [ ] 1.2 Implement the two-second buffer. Use numbered samples to verify early triggers, wraparound, exact continuity at the trigger and clean resets between utterances and sessions.
- [ ] 1.3 Implement the 600 ms quiet endpoint, ten-second total cap and fresh-trigger rule. Test a 300 ms pause, continuous noise, repeated triggers, cap ties, premature EOF, cancellation and a stalled receiver. Verify no incomplete decode, retry or fallback stream.
- [ ] 1.4 Document a synthetic replay in the field guide. Run it offline and check its expected byte counts with microphone, network, model loading and audio persistence disabled.

## 2. Evaluate a real detector separately

- [ ] 2.1 Screen local streaming options for “Denise” and document a candidate's version, license, input requirements, model availability and runtime constraints. If none qualifies, record the blocker and leave real-detector results unavailable.
- [ ] 2.2 Support a separately prepared qualifying detector when available. Test timing and reset behavior with a substitute, then verify the prepared model offline if available. Document how the report distinguishes scripted runs.
- [ ] 2.3 Replay the same marked English inputs through continuous Silero and triggered intervals with Studio FP16 Turbo. Test with a substitute decoder that a missed wake, clipped name, omitted name, capped interval and complete phrase are scored separately without changing v1 output.
- [ ] 2.4 Document label format, matching windows, held-out sessions and reporting. Test false triggers per negative hour, payload ratios, source delays, processing times and resource reporting on known timelines. Verify missing denominators stay unavailable and reports contain no private text or audio.

## 3. Check the comparison end to end

- [ ] 3.1 Run the offline pytest suite and verify the v1 example checksums. Confirm default live behavior stays unchanged without contacting Denise or requiring the owner's C++ project.
- [ ] 3.2 Run the documented comparison with available local inputs and prepared models. Summarize aggregate results or specific blockers by condition, separating scripted, synthetic and recorded evidence. State whether more offline data or a separately reviewed hardware trial is justified.
