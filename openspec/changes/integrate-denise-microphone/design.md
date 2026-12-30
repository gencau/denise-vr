# Design

## Context

Denise has face-board-v1 and firmware 0.25.1. The [board definitions](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/robotd-params/src/board.rs#L30-L42) identify the shared beta main board. Pollen’s [recorder](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/duckctl/src/record.rs#L1-L12) reads audio over SSH separately from video. Its [capture command](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/duckctl/src/record.rs#L251-L254) and [device default](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/duckctl/src/main.rs#L1380-L1390) give us a starting point. The [optional petting detector](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/robotd/src/main.rs#L2918-L2939) can also read this input. Actual routing and availability on Denise remain unverified.

## Goals / Non-Goals

Measure whether speech reaches the Studio intact, whether the detector finds it and whether Turbo recognizes it. Preserve an unfiltered baseline for future experiments. No robot-side installation, video, policy changes, automatic motion, denoising, new speech detector or model comparison.

## Decisions

### Isolate remote access

Introduce `denise-vr acoustic check`, `listen`, `record SESSION` and `replay SESSION` under one new command group. The first three require an explicit `--target` pointing to an owner-configured, trusted SSH host. Replay takes no target. Existing commands retain their local-only behavior. Keep credentials in the owner’s SSH configuration.

Use system SSH over Wi-Fi with strict host verification, noninteractive authentication, no forwarding or pseudo-terminal, and a validated destination argument. Launch a fixed remote command with no user-supplied shell fragments. Use `arecord -q -D default -f S16_LE -r 48000 -c 1 -t raw` with bounded durations for checks and takes. This reuses Pollen’s audio path while avoiding the video recorder and its dependencies. Show the selected target and capture state. Never silently reconnect, change devices, restart services or adjust mixer settings.

Drain stderr separately. Reassemble arbitrary byte chunks into 960-sample, 20 ms blocks of mono signed little-endian PCM. Convert to float32 for the existing detector. Detect startup timeout, sustained read stalls, incomplete samples, early exit and reported overruns. On failure or Ctrl-C, discard unfinished audio, close the stream and reap the SSH child with bounded cleanup. Test remote capture release before continuing to longer sessions. Raw PCM has no source timestamps or sequence numbers, so report observable gaps and failures without claiming exact packet loss.

### Preserve the Studio baseline

Use a short diagnostic first, without loading Whisper. Show received duration, RMS and peak dBFS, full-scale sample count, digital silence and delivery gaps. Include an owner-spoken check to verify that the selected input responds.

For listening and timed takes, validate and prepare the pinned local FP16 Turbo checkpoint before opening SSH. Reuse the existing 20 ms detector, 200 ms pre-roll, 600 ms pause and 10 s phrase cap. Record the threshold used. Keep reading while inference runs, report dropped phrases and invalidate affected benchmark trials. Resample each completed phrase to 16 kHz with the existing helper. Preserve automatic language detection, decoding options and the versioned equivalence list. Never feed prompt text or labels to Whisper.

### Collect controlled evidence

Keep separate owner-only acoustic sessions under the existing private benchmark root. Disclose retention before capture. Keep each take in RAM until acceptance. Store accepted PCM16 WAVs with a versioned manifest, checksums, condition, actual distance or unknown, speaker alias, prompt ID or noise label, sample offsets, timing and quality flags. Preserve leading and trailing background audio. Allow resuming without overwriting previous takes. Store no SSH credentials. Obtain consent for any voices included in background speech.

| Condition | Speech | Purpose |
| --- | --- | --- |
| Stationary, quiet room | None | Ambient noise and false triggers |
| Stationary, 0.5 m, 1 m and 2 m | Same bilingual prompts at each distance | Range |
| Owner-controlled walking | None | Mechanical noise and false triggers |
| Owner-controlled walking, roughly 1 m | Same prompts | Paired comparison with stationary 1 m |
| Stationary, 1 m with background conversation | Same prompts | Competing voices |

Begin with stationary noise and a short bilingual pilot at 1 m. For full comparisons use all 22 prompts per spoken condition and aim for 60 seconds of noise per motion state, accumulating shorter takes as needed. Keep speaker, room, surface, orientation and gain consistent where possible. Log deviations, especially moving distance. The owner operates Denise separately. No timed movement instructions, control channel or movement commands are part of the application.

### Score the detector separately

Use one utterance per prompted take. During offline review let the owner mark speech start and end against the retained waveform, independently of detector output. Keep annotations separate from immutable audio. Replay both the marked interval and the entire take through their respective paths. Reset detector state between takes, include real trailing silence and count phrases still open at the end as unfinished. Match detected intervals by overlap with the reference. Count extra fragments and join overlapping outputs once in time order for scoring. Count a missing detection as empty text. Report out-of-window events separately.

Use noise-only takes for triggers and nonempty transcripts per minute, including measured duration. Report noise spectra with a consistent Welch power estimate. Estimate SNR from mean-square power using `10 log10((P_mixed - P_noise) / P_noise)` with matched background conditions. Flag missing, clipped, zero-noise or nonpositive estimates as unavailable. Mechanical noise varies over time, so include the raw level distributions.

Collect Studio monotonic arrival times by block and final transcript emission times during timed recording. Use the annotated end block to estimate speech-end-to-text delay at the receiver, including segmentation, queuing and decoding. This excludes transit before arrival. Only report true acoustic end-to-end delay with an independent synchronized reference. Report offline decode time separately. Include median, p95, denominators, per-language WER, exact and equivalent hits, capture and decoder settings, host and model identity. Save a fresh private report and print aggregates only.

## Risks / Trade-offs

- Continuous footsteps may hold the detector open until the cap. Count unfinished and capped phrases alongside false triggers and misses before tuning thresholds.
- Short trials or variable distances can distort comparisons. Mark partial coverage and compare matching prompt IDs and conditions. Historical Mac results provide context only.
- Microphone contention or excessive stream load may affect Denise. End the session on conflict or abnormal behavior and leave existing services untouched.

## Migration Plan

Update the project guidance during implementation to allow only owner-initiated acoustic capture for this milestone. Leave the Mac defaults and previous reports intact. Validate offline with synthetic streams first. Conduct hardware checks only in a separately authorized owner session. Stopping the remote command returns the Studio to its local workflow with no persistent robot changes.
