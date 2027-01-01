# Design

## Context

The [previous experiment](../benchmark-adaptive-noise-suppression/design.md) produces deterministic 16 kHz mixtures. Its two-way report assumes Silero update counts and an adaptive filter. RNNoise needs a different comparison because it processes 48 kHz audio. The [research note](../../../RESEARCH-NOISE-SUPPRESSION.md) describes the synthetic results and their limits.

## Goals / Non-Goals

Measure changes in recognized commands and offline processing cost with one pretrained RNNoise configuration. Preserve existing prompt wording, French equivalents, decoder settings and source data. No training, new recordings, live logging, intent dispatch or changes to listening behavior.

## Decisions

### Keep the experiment explicit

Use a sibling benchmark command. The existing adaptive benchmark remains usable without RNNoise. Reuse mixture preparation, Turbo preflight, synchronized decoding, scoring and private publication. Keep the new three-way validation and RNNoise metadata separate from the two-way report. Avoid a general plugin system.

```sh
uv run --offline denise-vr benchmark rnnoise \
  --speech owner-01 --speech owner-02 --speech owner-03 \
  --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

Require one or more complete speech sessions. Preserve the existing version 1 mixing protocol and selection fingerprint. Start with one speech session for verification. With the current three sessions, expect selection prefix `64ec226ae7f2`. Investigate any difference before comparing with earlier results.

### Make RNNoise optional and reproducible

Use a small Python binding to the [Xiph C API](https://github.com/xiph/rnnoise/blob/main/include/rnnoise.h) via ctypes. Prepare a pinned source revision and matching pretrained weights separately on each Apple silicon Mac. Document checksums, build steps and a project-local ignored library location. Verify the prepared library against its setup manifest before loading it. Record source, weights and binary identities. Fail clearly on missing assets, unsupported ABI or incompatible frame size. Tests use a stand-in by default and exercise the pinned build in a separate integration check.

Use the built-in pretrained model and 480-sample frames. Follow the [reference example’s PCM scale](https://github.com/xiph/rnnoise/blob/main/examples/rnnoise_demo.c) with floating-point samples in signed PCM16 units, avoiding integer rounding at Denise’s quiet levels. Release state even on failure. Discard the returned voice probability for recognition decisions. A file-based demo would write intermediate audio and complicate boundary handling.

### Preserve three aligned inputs

Prepare all windows once per mixture. Leave the raw signal unchanged. Use identical fixed polyphase resampling and reversible PCM scaling for the conversion control and filtered input. Only the filtered path processes frames. Never normalize, apply automatic gain, clamp out-of-range samples or skip quiet examples.

Derive the fixed delay from the [pinned processing code](https://github.com/xiph/rnnoise/blob/main/src/denoise.c) and confirm with a known time-aligned fixture before real scoring. Record it in samples. Pad the last frame, flush delayed output with zeros, remove the leading delay and cut to the original 48 kHz span before downsampling. Validate timing with signals near both boundaries and in the middle. A direct comparison of raw and enhanced audio alone would confound resampling with suppression.

### Preserve paired evidence

Warm Turbo once outside timing. Rotate the three input orders across mixtures and seeds. Reset the MLX seed before each decode. Store each trial once. Calculate RNNoise versus raw for overall effect and RNNoise versus conversion alone for suppression effect. Show raw versus conversion changes as a check. Score strict and equivalent gains, losses, misses and retained commands. Include conversation in word error rate. Show counts, per-seed variation, distinct clips and stationary regressions in each language.

Record per-window conversion and suppression costs separately from synchronized decoder times, including median, p95 and counts. Use an independent versioned JSON report in the first speech session alphabetically. Include the existing source records and run metadata plus conversion settings, delay, padding, processing identities and per-trial diagnostics. Validate before atomic publication. Retain under the existing owner-only report policy until deleted. Print only aggregate outcomes and run identifiers.

### Use results to guide the next experiments

These are follow-up proposals, outside this implementation.

1. **Noise dictionary.** Pool one take per condition to learn recurring noise patterns. Test only on mixtures using the other takes, then swap. Give the filter no pace label. Compare each candidate against the same raw inputs. Keep the stationary baseline available even if walking results disappoint.
2. **Real household speech.** Start on the Studio with an owner-initiated stationary session. Use that designation only as a test label. Compare the raw path and promising candidates on the same approved recordings, processing the native 48 kHz signal. Include quiet, bird sounds, other voices, and periods without commands. Evaluate false activations, missed speech and response delay independently of transcription. Keep slow and fast walking as later test conditions.
3. **Dry-run command mapping.** Require the Denise wake word and deterministic French or English matches. Map the seven existing bilingual command pairs to text-only intent IDs for sit, stand, yes, no, follow, dance and come here. Keep conversation, ambiguous matches and missing wake words separate. Display the proposed intent or rejection reason. No physical actions or implied robot support.
4. **Debugging and improvement.** For explicit household trials, propose private, rotating local event logs outside Git. Record session-relative times, motion and background labels, audio levels and gaps, detector boundaries, model and filter versions, decode delay, wake decision, predicted intent and rejection reason. Allow owner corrections and a timestamped “missed command” marker independent of detection. Distinguish unreviewed events from verified labels. Keep transcripts and audio off by default. Offer separate, explicit retention of selected examples for review, with a deletion policy agreed before capture. Keep later evaluation sessions separate from examples used for tuning.

## Risks / Trade-offs

- Upsampling cannot recover frequencies above the original bandwidth → validate on native recordings before choosing a live path.
- Six noise takes and repeated seeds provide limited independent evidence → review individual losses by language, pace and session. Flag stationary losses even when total accuracy rises.
- A third decode increases runtime → use one complete session to verify the pipeline before the full run. Compare costs independently of live latency.
- Low signal levels may defeat pretrained suppression → retain empty and degraded cases. Treat any gain experiment as a separate comparison.

## Migration Plan

Add an optional local setup and a new command. Keep existing report schemas, captures and defaults unchanged. Removing the optional library disables only this benchmark.
