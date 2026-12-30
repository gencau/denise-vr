# Design

## Context

The implemented `benchmark-whisper-models` change is still unarchived. Its CLI, private storage and version 1 prompt set are the baseline. The existing runner fixes seed 42 in each worker and saves only the final text and timings. Its single-run report lacks retry counts, so it cannot serve as one of the five observed repetitions.

## Goals / Non-Goals

Separate variation on identical audio from the effect of new recordings. Preserve the original comparison and the live decoder. No new training, intent matching, automated recording or model selection belongs in this experiment.

## Decisions

### Pair the seeds across configurations

Add `uv run --offline denise-vr benchmark repeat owner-01`. Reuse session validation, checkpoint verification and waveform preparation once. Use seeds 42, 43, 44, 45 and 46 in that order for every model and language mode. A different seed per configuration would confound the comparison.

For each seed, run the six configurations sequentially, rotating the starting configuration to reduce ordering effects. Pass the seed explicitly into each fresh worker. Use the existing unscored warm-up, then reset the MLX seed just before scoring. Retain automatic and known-language hints, identical clip order and the current decoder options. Log execution order, preparation time, first decode and peak allocation separately. Preserve the existing single-run path and command.

### Count actual sampling calls

In the installed mlx-whisper 0.4.3, each decoding window begins at temperature zero. Repetition can trigger retries at 0.2 and 0.4. Returned segments can be dropped or share a decoding window. Counting their final temperatures would miscount attempts.

In the repeatability worker only, temporarily wrap the loaded Whisper model's decode method. Forward calls unchanged and record the temperature passed to each call. Restore the method in a finally block. Reset counters per clip and exclude warm-up. Verify this narrow integration against the installed package with a real decode. Fail explicitly if the observer cannot see the calls. Do not raise temperatures to force variability.

### Freeze a second scoring rule

Use version 1 of the following French-only table after existing normalization. Map complete recognized token sequences to canonical sequences, then compare with the actual reference. No partial, phonetic or global word substitutions.

| Recognized phrase | Canonical phrase |
| --- | --- |
| denise dit oui | denise dis oui |
| denise dit non | denise dis non |
| denise vient ici | denise viens ici |

All other token sequences retain their original meaning for scoring. Store the version and table in each private report. Preserve raw text, word edits and exact scores. The decoder never receives the table. These variants were identified on owner-01, so equivalent accuracy on this set is exploratory.

### Report what changed

- Group by model, mode and language. For each seed, compute corpus WER over 11 clips and exact and equivalent hits over seven commands. Report the mean and sample standard deviation across five rates, with counts and percentage-point units for dispersion.
- For each clip count distinct normalized transcripts and the most frequent transcript's share of five. Report how many clips were identical across all five trials. Preserve empty strings as outcomes and distinguish consistently wrong clips from variable ones.
- Count positive-temperature calls and observations with at least one such call. Show the latter as a fraction of scored observations. Flag groups with no sampling. Zero variation alone cannot establish that retries are deterministic.
- Pool warm times across seeds for each model and mode. Compute median and nearest-rank p95 (sorted item at one-based rank ceil(0.95 × N)) for all 110 observations and separately for 70 command observations. Exclude capture pauses, loading and warm-up.
- Validate every expected model, mode, seed and prompt ID exactly once. Publish a distinct versioned JSON report atomically with the existing privacy controls. Log only aggregates and the report path.

## Risks / Trade-offs

- Five seeds on one recording set measure repeatability on 22 utterances. They provide no extra speaker diversity. Document using the existing recorder later for owner-02 at a different speaking pace and owner-03 at a different microphone distance. Freeze the table first. Compare per-session results on the same host without pooling distinct takes as seed repeats.
- Thermal load and background tasks can affect latency. Compare measurements on the same Mac and describe differences without attributing them solely to decoding randomness.
- Thirty fresh workers cost more startup time. Isolation retains comparable memory measurements and prevents cached state from carrying over.
