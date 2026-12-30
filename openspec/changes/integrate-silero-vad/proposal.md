# Integrate Silero voice activity detection

## Why

Walking noise held the current volume detector open until its ten-second limit in each of four 15-second recordings, producing four unwanted transcripts. An offline Silero trial detected no speech in that minute and one segment in each of 66 Mac speech clips. We still need to measure how much real speech it preserves through Denise’s microphone while she walks.

## What Changes

- Offer Silero as an opt-in detector for acoustic diagnostics, live transcription, guided recording and offline replay. Keep the existing RMS detector available and the default for new capture sessions.
- Run detection locally on the Studio before bilingual FP16 Whisper Turbo. Keep the raw 48 kHz recordings unchanged and use the same streaming detector for live input and replay.
- Preserve detector settings with recordings and results. Support replay of existing sessions with either detector, including noise-only takes.
- Compare false triggers, unwanted transcripts, missed speech, command recognition and timing under matched stationary and walking conditions at 1 m. Review the results before considering any default change.

## Capabilities

### New Capabilities

- `acoustic-speech-detection` — Select a local speech detector, segment Denise’s audio consistently and compare results on identical recordings.

### Modified Capabilities

## Impact

The acoustic CLI, phrase detection, session metadata, reports, field guide and offline tests gain optional Silero support. The new runtime and model are prepared separately. Existing SSH transport, recording consent, local Mac microphone workflows and Whisper settings stay intact. This change adds no gain, denoising, wake word, command execution or robot-side software.
