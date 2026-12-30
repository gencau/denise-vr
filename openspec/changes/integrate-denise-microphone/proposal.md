# Evaluate Denise’s microphone with Studio transcription

## Why

The Studio recognized all 42 recorded commands with the approved French equivalents. Those recordings came from a Mac microphone. We need to measure what Denise hears at different distances and whether footsteps trigger or mask speech before choosing a noise filter.

## What Changes

- Add an opt-in, audio-only path from Denise over SSH on local Wi-Fi. Check microphone access, signal quality and stream continuity before live listening.
- Run multilingual FP16 Whisper large-v3 Turbo on the Studio. Preserve the Mac microphone workflow and keep recognized speech as text.
- Collect owner-approved noise samples and bilingual prompted takes under labelled conditions. The owner alone controls walking, independently of this software.
- Compare manually isolated speech against the existing automatic phrase detector on the same audio. Measure false triggers, missed speech, recognition quality and response time before changing the detector.
- Keep ordinary listening ephemeral and allow private offline evaluation of accepted recordings.

## Capabilities

### New Capabilities

- `denise-microphone-evaluation` — Diagnose and transcribe an explicitly selected robot microphone and measure the effect of distance and mechanical noise on Studio recognition.

### Modified Capabilities

## Impact

Adds separate acoustic evaluation commands, an SSH audio input, private evaluation data, offline tests and a field guide. Existing local transcription and benchmark commands retain their no-contact guarantees. Implementation must document the narrow exception for explicit microphone sessions before any hardware test. Planning grants no device access. Robot control, firmware or configuration changes, camera capture, wake words, filtering, quantization and onboard inference are outside this change.
