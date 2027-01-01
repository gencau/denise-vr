# Design

## Context

The existing recorder accepts 15-second noise takes alongside optional speech prompts. Sessions already have validated 48 kHz mono PCM16 WAVs, arrival timestamps, checksums and motion and background labels. Existing replay loads Turbo and evaluates one session. The new comparison needs only the recordings and metadata.

## Goals / Non-Goals

Keep the unit of reuse small enough to identify the same samples on either Mac. Make the comparison useful before all recordings arrive. Keep detector selection, speech annotations, live timings, robot interaction and suppression decisions independent of this analysis.

## Decisions

### Collect with the current recorder

Use separate names, the same surface and room, and the short buffer profile. Record noise alone. Omit speaker distance because nobody is speaking. The existing required speaker field takes a pseudonym. An owner with the Studio SSH master open can start with the following existing command.

```sh
uv run --offline --extra silero denise-vr acoustic record motor-still-01 \
  --target denise --shared --buffer-profile short --detector silero \
  --speaker owner --background quiet --motion stationary
```

Press `n` to start each take and `a` after capture to accept, then `q` at the next prompt after two accepted takes. The owner can discard, stop or resume at any point. Use one session at a time. The owner alone controls Denise separately and can have someone else operate the Studio. Avoid incidental speech and repeat accidental interruptions.

| Suggested session | Recorder motion | Offline label | Purpose |
| --- | --- | --- | --- |
| motor-still-01 | stationary | stationary | Room and idle baseline |
| motor-slow-01 | walking | slow | Normal slow walking with turns |
| motor-fast-01 | walking | fast | Normal fast walking with turns |
| walking-1m | walking | unknown | Retain the existing four unlabeled takes |

Two 15-second takes per condition give six takes and 90 seconds of new audio. Label each walking session by its usual pace. Let Denise turn naturally during both slow and fast walking, including any brief slowdowns. No straight path or separate turning session is required. If a take includes time before or after walking, note the usable offsets from Receiving. Keep turns within that interval. Use a separate unknown session if the overall pace is unclear.

### Select sources during analysis

Use one local command. Give each session an explicit label using repeated `--source LABEL SESSION` pairs. Default to every accepted noise take in the session. Optionally use `--interval SESSION TAKE START END` once per take in decimal seconds, relative to its first sample. For example, the proposed interface is

```sh
uv run --offline denise-vr acoustic noise-profile \
  --source stationary motor-still-01 --source slow motor-slow-01 \
  --source fast motor-fast-01 --source unknown walking-1m
```

Append `--interval motor-fast-01 noise-1 2 9` only when those offsets match the actual run. Validate finite increasing times inside the source and round to the nearest 48 kHz sample. Use half-open intervals and reject empty results. One selection per session and one interval per take prevent double counting. Reject repeated source take checksums across sessions containing copied evidence, while allowing legitimate identical digital silence to be flagged as unusable. Group by label and recorded background. Require stationary motion for the stationary label and walking for the other labels.

A new recorder schema would force duplicate metadata into previously collected sessions. Explicit selection works with both manifest versions, keeps room labels available for later household work, and lets the owner correct selections without rewriting evidence.

### Keep a portable index

Use the existing session lock and validation for each source. Read through the existing PCM integrity checks. Build the report only after all inputs succeed. Avoid calling replay, which would load models and decode noise.

Use one new private JSON file per successful run inside the first session in sorted name order. Use the existing atomic private writer and a unique filename. The report doubles as the library index. Record version, source session names, noise IDs, WAV hashes, capture settings, background, motion, selected sample offsets, original and selected lengths, measurement settings and per-take results. Exclude SSH details, transcripts and absolute source paths. Hash the sorted canonical selections including labels, background and hashes, keeping analysis version and creation time separate. This permits future comparisons over the same audio even when the algorithm changes. New accepted takes change membership and the fingerprint. No database, audio export or mutable global catalog is necessary.

### Measure frequency and timing separately

- Use original selected samples for RMS, peak and full-scale counts. Count arrival gaps over 100 ms between consecutive selected blocks. Preserve whole-take warning counts separately. Keep stationary readings even at low levels.
- Follow the existing phrase resampling path to 16 kHz on each selected interval. For each complete nonoverlapping second, compute Welch power with a 4,096-sample Hann window and 50% overlap. Sum bins using edges at 0, 150, 300, 1,000, 3,000, 6,000 and 8,000 Hz. Include Nyquist in the final band. Normalize each nonzero spectrum before averaging equally across seconds. Report included and excluded counts. The earlier exploratory active-level cutoff would bias a quiet baseline, so use all selected seconds and identify this measurement version separately.
- For the rhythm of level changes, use 10 ms log RMS with a documented finite floor. Detrend four-second windows at one-second steps within a take. Estimate the largest Hann-windowed periodogram peak from 0.8 to 10 Hz. Report the median, spread and window count per group. Mark constant, silent or insufficient material unavailable. This describes acoustic modulation only. Short windows, harmonics and overlapping samples limit interpretation.
- Show aggregate coverage by condition with missing groups, take counts, original seconds, selected seconds and quality flags. Distinguish reaching two takes from reaching 30 usable seconds. Skip zero-power denominators and explain unavailable values. Do not infer recognition quality from noise alone.

## Risks / Trade-offs

- Turns may temporarily change the pace. Interpret comparisons as typical noise during slow and fast walking, including turns. These recordings cannot isolate the effect of steering.
- One transient can dominate a whole-take spectrum. Preserve the original, flag clipping and weight seconds equally.
- Private references depend on retained sessions. Document the index location and deletion behavior. Keep the referenced WAVs and manifests together when moving between Macs.
- Two takes are a pilot. Later suppression evaluation needs independent speech through Denise, paired unfiltered controls and separate tests with consenting household participants.

## Migration Plan

Existing capture, marking and replay remain available unchanged. The owner can collect takes before the analysis command ships. Verify offline against the legacy walking minute, then add new sessions as available. Removing an individual generated index leaves every source recording intact.
