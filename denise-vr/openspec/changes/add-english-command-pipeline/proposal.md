# English voice commands in dry-run mode

## Why

Denise needs a way to show which English commands she understood in everyday household noise. A separate C++17 interpreter lets us test command decisions today on the Studio and check portability to ARM64 Linux before considering deployment on Denise.

## What Changes

### Python plan — Codex in `denise-vr`

- Extend `denise-vr acoustic listen` with explicit English decoding and JSON Lines output. Keep automatic bilingual recognition and plain text as the existing defaults.
- Publish the versioned event format, synthetic input examples and expected decisions. Verify the listener independently with offline Python tests. This is the full scope of an automated apply.

### C++17 plan — project owner in `denise-brain`

- The owner creates the sibling repository and writes all its files, including build configuration, source, tests and documentation. Follow the [C++ learning plan](design.md#cpp-learning-plan) at the owner's pace.
- Extract whole-word candidates for seven English commands after “Denise” in the same phrase. Keep the exact-phrase baseline for final decisions and explain rejections. Keep accepted wording in a small, validated TOML dictionary.
- Support opt-in, bounded diagnostics and owner corrections for stationary household trials. Keep audio out of the interpreter and transcript retention off by default.
- Build and run interpreter tests on Apple silicon macOS and ARM64 Linux. When the owner is ready, compare both applications using the same examples, including negative cases.

## Capabilities

### New Capabilities

- `transcription-events` — Optional English recognition and machine-readable final phrase events from the Python listener.
- `english-command-interpretation` — Portable English matching, mock decisions, replay and private diagnostics in the standalone C++ application.

### Modified Capabilities

## Impact

The [Python checklist](tasks.md) and the owner's C++ learning plan can proceed independently. The two behavior specs describe the eventual pipeline. Completing the Python checklist establishes only the producer side. Keep the C++ spec as an acceptance reference and verify both sides before archiving the combined change.

Codex may explain concepts, offer hints or review the owner's work on request. A request to apply this change does not authorize Codex to create or edit `../denise-brain`, supply a C++ solution or complete the owner's exercises. Neither application imports or links the other.

The separate [intent validation plan](../add-intent-validation/proposal.md) assigns classifier training, evaluation and the standalone C++17 scoring library to Codex. The owner retains candidate extraction, integration and final decisions in `denise-brain`. The baseline runs independently with no classifier. Both the listener and the v1 examples remain unchanged by that follow-up.

The first trial uses unfiltered microphone audio, Silero and local FP16 Turbo on the Studio. Stationary is an owner-supplied test condition. No movement, robot adapter, firmware changes, on-device installation, network service, noise suppression, LLM or French command mapping is included.
