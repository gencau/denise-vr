# Benchmark RNNoise on Denise’s recordings

## Why

The first adaptive filter lost five walking command cases and recovered none in the [synthetic pilot](../../../RESEARCH-NOISE-SUPPRESSION.md). Test pretrained RNNoise first to learn whether a lightweight suppressor helps bilingual recognition while preserving the 39 of 42 stationary commands already understood by Turbo.

## What Changes

- Add an offline RNNoise comparison using the existing speech sessions, stationary noise and both walking paces with natural turns.
- Compare the original mixture, a conversion-only control and RNNoise on the same utterance. This separates the cost and effect of converting to 48 kHz from suppression.
- Report command gains and losses, word errors and processing time by language and condition. Keep private diagnostics sufficient to reproduce a missed command.
- Keep the previous adaptive experiment and all listening defaults intact.

## Capabilities

### New Capabilities

- `rnnoise-benchmark` — Evaluate pretrained RNNoise with matched sample-rate controls and private, reproducible diagnostics.

### Modified Capabilities

## Impact

Extend the offline benchmark CLI, reuse the existing mixture and scoring code, and document optional local RNNoise setup on both Macs. No training, microphone access, command execution or live logging in this change.

Next, test a dictionary learned from separate noise takes. Then evaluate real household speech and dry-run command mapping, starting with owner-declared stationary sessions. This sequence leaves stationary use independent of progress on walking accuracy.
