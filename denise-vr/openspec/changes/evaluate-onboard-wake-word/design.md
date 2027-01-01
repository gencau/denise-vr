# Design

## Context

The [current listener](../../../ACOUSTICS.md#listen-on-the-studio) receives
48 kHz mono PCM16 over SSH before it can discard silence. That is 96,000
audio bytes/s or 345.6 MB/hour before transport overhead. The [English
pipeline](../add-english-command-pipeline/design.md#two-separate-checks-for-denise)
uses the name in the transcript to validate commands. That check stays in place.

## Goals / Non-Goals

Find out how much audio an acoustic keyword detector could keep on Denise
and what recognition quality it would cost. Start with offline English replay
on a Mac. Leave model training, deployment, live transport, French tuning,
noise suppression, command matching and the owner's C++ project outside
this experiment.

## Decisions

### Simulate the proposed split before choosing a robot runtime

```text
Denise (simulated)                          Studio
mic → rolling buffer + keyword spotter
      idle                              →  zero audio
      trigger → buffered name + tail    →  English FP16 Turbo
      local end of speech → close           ↓
                                            unchanged v1 text event (future integration)
```

A speech detector alone would also open on household conversation. Use
keyword spotting to open and speech activity to close. A Studio-side wake
detector would still require continuous transmission. Simulate the boundary
with an in-memory receiver that counts bytes, including failed attempts.
Keep v1 JSONL and the interpreter out of the simulation. Use the recognized
string exactly as returned. A future integration must retain source sample
offsets, identify the actual endpoint detector and distinguish deliberate
idle periods from delivery gaps before emitting compatible events.

### Define one bounded interval per trigger

- Replay blocks of 20 ms in original 48 kHz sample order. Keep up to 100
  blocks (96,000 samples, 192,000 bytes) in a RAM ring. Resample separately
  for the detector if necessary. Map its decision to the block available
  when it fires, including any model delay.
- At trigger sample boundary `t`, forward `[max(reset, t − 96000), t)`
  followed by audio starting at `t`. A shorter history is valid. Starting
  capture only after detection would often lose the name.
- Simulate a local speech endpoint using the existing Silero configuration
  as a reference. Track activity continuously and count 600 ms of consecutive
  quiet from the trigger or last subsequent speech, whichever is later.
  Stop at that endpoint or 480,000 samples from interval start, including
  pre-roll. The cap takes precedence on a tie. Ignore triggers while open.
- Decode the completed interval once, without a second segmentation pass
  that could remove the name. Record cap status even when the text looks
  complete. Clear history at closure. Require a new detection after release
  before reopening. On failure, cancellation or premature EOF discard the
  partial interval and reset. Never spool audio to disk or retry a backlog.

### Separate buffer correctness from model accuracy

First use numbered samples, known trigger times and scripted speech activity.
Then screen a locally runnable streaming model for “Denise”. Record model
identity, license, sample format, threshold, version and deployment dependencies.
Skip model scoring if a suitable prepared model is unavailable. Scripted
triggers can establish byte counts and boundaries only.

Compare the current continuous Silero path and triggered path on identical
marked timelines with the same English FP16 Turbo settings on the Studio.
Reuse private English recordings and motor-noise material where compatible.
Label synthetic mixes separately. Hold out sessions from tuning. Separate
stationary, slow and fast walking, keeping turns with their pace. Include
quiet, household speech, similar names and bird noise as available. Mark
missing groups and avoid inferring false-trigger rates from command clips.

Report the following separately for each condition.

- Count forwarded PCM bytes divided by continuous PCM bytes for the same
  duration. Show idle and total bytes, including false activations. Exclude
  transport overhead and avoid projecting a household duty cycle from clips.
- Match each trigger once to a marked wake attempt using a declared timing
  window. Report missed attempts, unmatched triggers per labeled negative
  hour, and negative duration. Count a spoken name without a command
  separately from a false acoustic trigger.
- Check marked name and command coverage against sample intervals. Compare
  complete reference phrase retention on both paths, including losses from
  missing triggers, clipping, caps and transcription errors. Avoid treating
  recognition as an interpreter decision.
- Measure trigger delay from the marked name end, endpoint delay from the
  command end, decode time, host CPU time per audio second and peak memory.
  Separate source-clock intervals from processing time. No network latency
  or board performance is measured.

## Risks / Trade-offs

- Pre-roll may expose preceding conversation, and a false wake still sends
  audio → quantify the exposure and retain only aggregate results in Git.
- A missed wake is invisible to the Studio → score against independent
  annotations, including attempts that produced no event.
- Motor noise may hold speech activity open → enforce the cap, inspect cap
  frequency and keep stationary results separate.
- Host results may overstate feasibility → the [tagged build target](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/.cargo/config.toml)
  and [read-only firmware architecture](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/docs/design/architecture.md)
  leave runtime support, microphone sharing and available CPU and RAM to verify.

## Migration Plan

Keep this experiment opt-in and offline. Stopping replay leaves the
existing manual SSH workflow unchanged. Recommend further study only if
traffic falls and the report explains recognition losses and remaining
uncertainty. A separate owner-approved plan must verify a supported
application lifecycle, resource headroom, authenticated transport and
failure handling before any hardware trial. No firmware or service changes.
