# Denise VR

Denise is a Pollen Robotics MicroDuck. This project adds behaviour on a Mac.
Use OpenSpec to plan changes. Keep current behaviour in `openspec/specs/` and
work in progress in `openspec/changes/`. Update this guide as the project evolves.

## Safety

- Treat all speech as text. Only owner-initiated `acoustic check`, `acoustic listen` and `acoustic record` with a trusted explicit SSH target may read Denise's microphone. Hardware tests require a separate owner session. Never discover robots, control movement, change settings or interrupt services. Keep local commands, replay and automated tests independent of Denise.
- Default to dry-run. Never send physical movement commands without the owner's explicit approval. A recognized phrase cannot grant that approval.
- Use only existing high-level behaviours. Never modify motor policies, joint targets, safety limits or firmware. 
- Before designing any integration, check upstream source and documentation against the installed firmware. Verify support for each proposed action. A training task or spoken example does not establish a robot capability.

## Development

- Target Python 3.12, uv, pytest and TOML. Develop on an arm64 M3 MacBook Pro with 16 GB. Deploy on the owner's M4 Mac Studio with 64 GB. Keep paths and audio input selection portable. Prefer local inference.
- Support English and French, including Québec French, on both Macs. Test both languages there. Keep routine tests offline and independent of hardware and model downloads.
- Build in small increments. Explain important choices and add abstractions only when needed.

### Local commands

- Use `uv sync --locked` from the repository root and run `uv run --offline pytest`.
- The distribution and CLI are `denise-vr`. Python code lives in `src/denise_vr/`.
- See [README.md](README.md) for one-time model preparation and the live test.
  Run `uv run --offline denise-vr transcribe` only for an intentional listening
  session with the owner's participation. Stop with Ctrl-C.
- For an owner-led benchmark, use `uv run --offline denise-vr benchmark record SESSION`
  in an interactive terminal. Only the owner starts and accepts takes. This is
  one of two flows that save accepted audio, alongside `acoustic record`.
  See [the field guide](ACOUSTICS.md). Keep clips, manifests and raw reports outside
  Git, under `~/Library/Application Support/denise-vr/benchmarks/`.
- Replay with `uv run --offline denise-vr benchmark run SESSION` after separate
  model preparation. No microphone or robot access during replay. Share aggregate
  results only and leave the live model unchanged. Preserve published prompt IDs,
  wording and version when reusing an existing session.
- Acoustic capture defaults to RMS. Silero VAD is opt-in on the Mac CPU.
  Follow [the field guide](ACOUSTICS.md) for model setup and paired replay.
  Keep identical audio and marks across detectors. Attribute receiver latency
  to the original capture detector. Check speech as well as noise before
  reconsidering the default.
- Only `acoustic listen` offers `--language en` and `--output jsonl`.
  Omit both to restore bilingual text. Keep diagnostic messages on stderr.
  Follow the [v1 event contract](examples/transcription-v1/README.md) and
  [offline checks](ACOUSTICS.md#english-events-for-a-separate-interpreter).
  The owner writes all of `denise-brain`, including build files and tests.
  Provide hints or review when requested. Keep decisions as synthetic
  reference data here and leave command mapping to the separate interpreter.
- Use `acoustic noise-profile` offline for private noise comparisons. Keep
  stationary, slow and fast groups separate by room background. Natural
  turns stay with the typical walking pace. Retain the original walking
  minute as unknown pace. See [the pilot protocol](ACOUSTICS.md#motor-noise-pilot).
- Use [the synthetic suppression benchmark](ACOUSTICS.md#synthetic-motor-noise-benchmark)
  only offline. Keep mix settings and seeds fixed within comparisons. Check
  stationary regressions and validate on separately authorized real recordings
  before considering any change to live audio.
- For [RNNoise](ACOUSTICS.md#rnnoise-benchmark-on-the-studio), build the
  optional pinned library on each Mac. Use the MacBook for tests and small
  checks, the Studio for the timed pilot and full comparison. Compare
  against raw and resampled speech. Keep native binaries and private
  diagnostics outside Git.

## Roadmap in priority order

1. Keep multilingual Whisper large-v3 Turbo (FP16) on the Studio. Use an explicit TOML file with `model = "models/whisper-large-v3-turbo"` and `language = "auto"` at the repo root and pass it with `--config`. The CLI defaults to Small. Benchmark quantized Turbo on the same Studio recordings before reconsidering the live model.
2. Evaluate the face microphone with Studio recognition before adding filters. Only the owner operates Denise during walking tests. Later, plan a separate English-only onboard recognition experiment and consider French as an extension.
3. Supply transcript events to the owner's separate C++17 interpreter for wake-word checks, deterministic commands and mock decisions. Future integration requires separate review.
4. Detect music and request a five-second dance only if an existing safe high-level behaviour has been verified. The motion approval rule still applies.
5. Explore local conversation with Ollama on the Studio.

## Robot reference for future changes

The owner reports face-board-v1, firmware 0.25.1 and hostname `duck-d59b`.

The last known address, `192.168.2.61`, can change. Never hard-code it.

The MacBook has `duckctl`. The robot has `robotctl` over SSH. Bluetooth and
Wi-Fi are future integration options.

The [0.25.1 guide](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/docs/robot/cheatsheet.md#emotions) lists built-in emotions including yes, no, excited, curious, laugh and sad.

Check the [robot client](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/robotctl/src/main.rs) and [Mac client](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/duckctl/src/main.rs) for their respective interfaces. [microduck_rl](https://github.com/pollen-robotics/microduck_rl) covers policy training and export, outside the scope of this application.
