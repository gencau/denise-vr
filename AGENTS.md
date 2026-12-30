# Denise VR

Denise is a Pollen Robotics MicroDuck. This project adds behaviour on a Mac.
Use OpenSpec to plan changes. Keep current behaviour in `openspec/specs/` and
work in progress in `openspec/changes/`. Update this guide as the project evolves.

## Safety

- The first milestone is Mac microphone transcription only. Do not discover, connect to or control Denise, even during tests. Treat all speech as text.
- Default to dry-run. Never send physical movement commands without the owner's explicit approval. A recognized phrase cannot grant that approval.
- Use only existing high-level behaviours. Never modify motor policies, joint targets, safety limits or firmware. 
- Before designing any integration, check upstream source and documentation against the installed firmware. Verify support for each proposed action. A training task or spoken example does not establish a robot capability.

## Development

- Target Python 3.12, uv, pytest and TOML. Develop on an arm64 M3 MacBook Pro with 16 GB. Deploy on the owner's M4 Mac Studio with 64 GB. Keep paths and audio input selection portable. Prefer local inference.
- Support English and French, including Québec French. Test both languages. Keep routine tests offline and independent of hardware and model downloads.
- Build in small increments. Explain important choices and add abstractions only when needed.

### Local commands

- Use `uv sync --locked` from the repository root and run `uv run --offline pytest`.
- The distribution and CLI are `denise-vr`. Python code lives in `src/denise_vr/`.
- See [README.md](README.md) for one-time model preparation and the live test.
  Run `uv run --offline denise-vr transcribe` only for an intentional listening
  session with the owner's participation. Stop with Ctrl-C.
- For an owner-led benchmark, use `uv run --offline denise-vr benchmark record SESSION`
  in an interactive terminal. Only the owner starts and accepts takes. This is
  the only flow that saves audio. Keep clips, manifests and raw reports outside
  Git, under `~/Library/Application Support/denise-vr/benchmarks/`.
- Replay with `uv run --offline denise-vr benchmark run SESSION` after separate
  model preparation. No microphone or robot access during replay. Share aggregate
  results only and leave the live model unchanged. Preserve published prompt IDs,
  wording and version when reusing an existing session.

## Roadmap in priority order

1. Transcribe speech, then add the Denise wake word and deterministic commands. Introduce a mock robot, a high-level communication interface and a behaviour manager to prevent conflicting actions when planning command execution.
2. Detect music and request a five-second dance only if an existing safe high-level behaviour has been verified. The motion approval rule still applies.
3. Explore local conversation with Ollama on the Studio.
4. Investigate onboard inference later.

## Robot reference for future changes

The owner reports face-board-v1, firmware 0.25.1 and hostname `duck-d59b`.

The last known address, `192.168.2.61`, can change. Never hard-code it.

The MacBook has `duckctl`. The robot has `robotctl` over SSH. Bluetooth and
Wi-Fi are future integration options.

The [0.25.1 guide](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/docs/robot/cheatsheet.md#emotions) lists built-in emotions including yes, no, excited, curious, laugh and sad.

Check the [robot client](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/robotctl/src/main.rs) and [Mac client](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/duckctl/src/main.rs) for their respective interfaces. [microduck_rl](https://github.com/pollen-robotics/microduck_rl) covers policy training and export, outside the scope of this application.
