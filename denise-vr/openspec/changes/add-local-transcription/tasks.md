# Tasks

## 1. Project and settings

- [x] 1.1 Make uv and Python 3.12 available, scaffold the denise_vr package, add the audio, MLX and pytest dependencies, lock versions and ignore generated files and local models. Document setup and verify `uv sync --locked` and `uv run python --version` on arm64.
- [x] 1.2 Implement `denise-vr transcribe` argument parsing, TOML defaults and an example file. Verify help output and test default and explicit devices, relative model paths, thresholds, language choices and startup errors before capture.

## 2. Microphone and segmentation

- [x] 2.1 Capture mono float32 via sounddevice and report input readiness. Test device selection, denied access, missing inputs and cleanup with fake streams. Document input discovery and macOS permissions.
- [x] 2.2 Segment active speech and convert it to 16 kHz. Verify with synthetic 48 and 44.1 kHz inputs that silence produces nothing, initial sounds survive, 600 ms pauses end phrases and continuous speech splits at 10 seconds without duplicate samples.
- [x] 2.3 Bound pending work and recover from lost input. Test a slow consumer, discarded segments, overflow warnings and separation of audio before and after a gap.

## 3. Local recognition and terminal output

- [x] 3.1 Document and verify a one-time multilingual small model download. Load from a local path with network access disabled before capture. Test missing and invalid model errors and verify the decoder receives the intended language, waveform and transcription options.
- [x] 3.2 Connect capture to inference and flush final lines to stdout. Verify with injected audio and a fake decoder that bilingual results stay ordered, empty results disappear, diagnostics use stderr and Ctrl-C or fatal failures release the microphone.
- [x] 3.3 Add an offline integration test for spoken commands including “Denise, assis”, “Denise, debout”, “Denise, dis non”, “Denise, suis-moi”, “Denise, danse” and “Denise, est-ce que tu m'aimes ?”. Fail on network or robot tool use and check that the app saves no audio or transcripts. Run `uv run --offline pytest` without a microphone or model.
- [x] 3.4 Document the listening command, language modes, privacy boundary and a repeatable bilingual microphone check. Verify examples against CLI help and update AGENTS.md with working development commands.

## 4. End-to-end verification

- [x] 4.1 Run the prepared local model on the MacBook with controlled French and English speech. Verify offline output and compare automatic and fixed-language results. Report actual inputs, recognition errors and warm latency separately from model startup.
- [x] 4.2 With the owner participating, check live microphone capture, Québec French and English phrases, silence, continuous speech and Ctrl-C. Record observed pass or failure for each check and distinguish untested Studio hardware from verified results.
