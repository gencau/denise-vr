# Benchmark quantized Whisper Turbo

## Why

FP16 Whisper large-v3 Turbo is the Studio choice for bilingual transcription. We need a same-machine comparison to learn whether smaller weights improve response time or memory use while preserving French and English recognition.

## What Changes

- Prepare a 4-bit MLX copy from the pinned local FP16 Turbo checkpoint and verify that the decoder loads quantized weights.
- Replay each existing session with both variants under identical conditions. Measure automatic language detection first in the analysis and use known language hints as a diagnostic.
- Show which command hits are gained or lost, alongside word error rate, latency, peak MLX allocation and weight size. Preserve the existing French homophone rules.
- Document the explicit Studio configuration and how to compare all three sessions. Keep FP16 in use throughout.

## Capabilities

### New Capabilities

- `turbo-quantization-benchmark` — Prepare and evaluate reduced-precision Turbo against its source checkpoint on the same private recordings.

### Modified Capabilities

## Impact

Extends the benchmark CLI, local model preparation, replay, reporting, offline tests and README. Reuses the installed MLX stack. Existing benchmark protocols, live settings and recordings stay unchanged. No new audio capture, fine-tuning or robot access. English-only onboard recognition will be a separate experiment after the Studio evaluation.
