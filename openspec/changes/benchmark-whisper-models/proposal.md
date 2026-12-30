# Benchmark local Whisper models

## Why

Whisper small misheard short Québec French phrases in live tests, including “Denise, dis oui”. Replaying the same recordings through three models will show whether a larger checkpoint improves recognition enough to justify its latency and memory use.

## What Changes

- Add a separate, opt-in guided recorder for a reusable set of the owner's Québec French and English utterances. Save accepted takes locally outside Git. Ordinary transcription continues to discard audio.
- Compare multilingual small, large-v3-turbo and large-v3 offline on identical clips. Run automatic language detection and a fixed hint matching each clip's language.
- Show per-phrase errors, command exact matches, word error rate, startup time, warm latency and peak MLX memory. Separate French and English results so an aggregate cannot hide regressions.
- Keep the existing live default. Defer fine-tuning, command interpretation, wake-word detection and robot integration until the results have been reviewed.

## Capabilities

### New Capabilities

- `transcription-benchmark` — Collect private reference clips and compare local speech recognizers under repeatable conditions.

### Modified Capabilities

## Impact

Extends the `denise-vr` CLI and reuses microphone input, audio conversion and local inference. Adds private on-disk data and local reports for benchmark sessions only. Running the full comparison needs two more checkpoints on each participating Mac. Automated tests continue to use fake inputs and decoders.
