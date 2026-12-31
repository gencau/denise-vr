# Benchmark adaptive suppression of walking noise

## Why

The walking recordings have about 21–22 dB more noise than the stationary recordings, with similar frequency distributions at both walking paces. Before changing the Studio listener, measure whether one adaptive filter helps multilingual Turbo recognize the same words more reliably while preserving stationary performance.

## What Changes

- Add an offline paired benchmark using the 66 existing Mac speech clips and validated noise from the stationary, slow and fast sessions. Include turns within walking. Keep the older minute at unknown pace separate.
- Mix each utterance with each background in memory. Compare the original mixture with a version using conservative frequency-dependent attenuation over the same time window. Keep one configuration across all conditions.
- Use local Silero probabilities from the mixture to update the noise estimate during likely pauses and freeze it during likely speech.
- Report French and English command gains and losses, word error rate, decoding variation and processing cost. Make stationary regressions explicit. Keep raw evidence and transcripts private.
- Use the synthetic results to decide whether to test the candidate on real bilingual recordings through Denise. Synthetic mixes cannot reproduce her microphone's response to the speaker.

## Capabilities

### New Capabilities

- `noise-suppression-benchmark` — Evaluate adaptive suppression on reproducible pairs of noisy speech with fixed decoding conditions and separate stationary controls.

### Modified Capabilities

## Impact

Add a local benchmark subcommand, offline tests and documentation using the existing acoustic and benchmark modules, NumPy, SciPy, optional Silero installation and FP16 Turbo. No change to capture, live transcription, model defaults, firmware or robot behavior. Household noise, neural denoisers and live deployment remain separate work.
