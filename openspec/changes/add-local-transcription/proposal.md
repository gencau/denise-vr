# Proposal

## Why

Denise needs to hear short phrases in Québec French and English before we can judge whether voice commands will be reliable. A local terminal transcript lets us check what the microphone and recognizer hear without involving the robot.

## What Changes

- Initialize a Python 3.12 project managed by uv with pytest and an example TOML configuration.
- Capture the selected Mac microphone continuously and show original-language text as speech arrives. Support automatic language detection and fixed French or English.
- Keep speech on the Mac. Separate model preparation from listening so transcription can run offline.
- Treat every phrase as text, including “Denise, danse”. Defer wake-word detection, intent handling, robot access, music detection, LLMs and onboard inference.

## Capabilities

### New Capabilities

- `speech-transcription` covers local microphone input, bilingual transcription, terminal output and safe session shutdown.

### Modified Capabilities

## Impact

This is the first application in the repository. It adds a command-line entry point, microphone permission requirements, sounddevice, local Whisper inference, audio processing dependencies and a one-time model download. The MacBook Pro and Mac Studio share the same project and settings format. No robot software, credentials or connectivity are required.
