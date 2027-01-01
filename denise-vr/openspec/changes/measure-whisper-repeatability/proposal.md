# Measure Whisper repeatability

## Why

One replay per model cannot show whether the same clip receives different transcripts across runs. The first session also revealed French homophones that affect exact matches, so we need a second command score without losing the original transcription evidence.

## What Changes

- Add an offline repeatability run over the existing 22 clips, using five distinct recorded seeds for each of three models and two language modes. Preserve the existing single-run command.
- Measure transcription agreement, retry frequency, accuracy variation and warm latency, including the 95th percentile.
- Score commands both exactly and with a frozen list of three French phrase variants. Keep word error rate independent of that list.
- Reuse the same protocol for two later owner-led recording sessions. Keep comparisons across recordings separate from repeated inference on identical audio.

## Capabilities

### New Capabilities

- `benchmark-repeatability` — Compare independent decoder runs on a fixed speech dataset and report stability, accuracy and latency.

### Modified Capabilities

## Impact

Extends benchmark replay, scoring, private reports and tests. The existing recorder, 22 prompts, live transcription settings and model files stay unchanged. No new recording, fine-tuning, robot access or command execution is needed for the first experiment.
