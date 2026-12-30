# Design

## Context

The repository has no Python package or previous specs. The development MacBook Pro runs macOS 15.7.9 natively on an Apple M3 with 16 GiB. Its default microphone reports one input channel at 48 kHz. The shell resolves Python 3.13.3. Neither `python3.12` nor `uv` was on PATH during inspection. The owner reports an M4 Studio with 64 GB. Its audio devices have yet to be checked.

## Goals / Non-Goals

Use one foreground process with a terminal interface and deterministic tests that run without audio hardware. Start with final text after a pause or a bounded stretch of continuous speech. Word-by-word revisions, mixed-language decoding within a single phrase and background listening are outside this design. See [the proposal](proposal.md) for the milestone boundary.

## Decisions

### Run multilingual Whisper on Apple silicon

Use [mlx-whisper](https://pypi.org/project/mlx-whisper/) with [mlx-community/whisper-small-mlx](https://huggingface.co/mlx-community/whisper-small-mlx/tree/main). Both hosts can use [MLX](https://github.com/ml-explore/mlx) directly from Python. The multilingual small checkpoint is a reasonable first experiment for short phrases on the smaller Mac. Its weights are about 481 MB. [Whisper's model table](https://github.com/openai/whisper#available-models-and-languages) distinguishes it from the English-only small.en. Consider multilingual base if latency is too high or a larger model if accuracy dominates. Benchmark before changing the default. A separate whisper.cpp executable would add process management and audio transfer.

Prepare the weights once with a documented download into a git-ignored local directory. Use the same path relative to the project on either host by default. Resolve explicit paths relative to the TOML file. Verify the model directory and load it before opening the microphone. The [MLX loader](https://github.com/ml-explore/mlx-examples/blob/main/whisper/mlx_whisper/load_models.py) can interpret a missing path as a Hub ID, so enforce offline mode in the listening process and never pass an unresolved name.

Call [transcribe](https://github.com/ml-explore/mlx-examples/blob/main/whisper/mlx_whisper/transcribe.py) with an in-memory mono float32 waveform, task `transcribe`, quiet output and independent context per segment. Pass no language hint for `auto`, or pass `fr` or `en`. Use French for Québec speakers. Test regional vocabulary directly. There is no separate dialect setting in this design.

### Keep capture independent of decoding

Use a [sounddevice input stream](https://python-sounddevice.readthedocs.io/en/latest/api/streams.html) at the device's supported rate. A capture thread reads 20 ms mono blocks and segments speech. Blocking reads keep Python work out of the PortAudio callback. Keep a 200 ms pre-roll to preserve initial consonants. Start with a simple configurable RMS threshold and close after 600 ms below threshold or 10 seconds of speech. Consume each block once. Keep the beginning of a continuing phrase after a forced cut. A neural voice detector can wait until room-noise tests justify the added model.

Pass completed segments to the main thread through a queue of at most two waiting segments. If full, drop the oldest waiting segment and warn. Reset the current segment and pre-roll on input overflow. Resample each complete segment to [16 kHz](https://github.com/ml-explore/mlx-examples/blob/main/whisper/mlx_whisper/audio.py) using a band-limited method such as scipy.signal.resample_poly. Whole segments avoid filter discontinuities on every block. Run one decoder to preserve ordering. Flush each nonempty line immediately. Signal shutdown on error or interrupt, close the stream in a cleanup block, discard pending work and join the capture thread.

### Keep the interface small

Use `uv run denise-vr transcribe [--config PATH]` and Python 3.12's tomllib. Use the default input when no device is specified. Document device discovery and optional input selection, language, model directory and threshold in the example TOML. Keep stdout usable as plain text. Pass audio sources and the decode function into the pipeline for tests. No robot libraries, subprocess control, network clients for inference or behaviour framework belong in the listening path.

## Risks / Trade-offs

- Short French phrases may be misidentified → compare automatic detection with fixed French and English on the same examples. Record recognition errors separately from segmentation failures.
- Noise may trigger spurious text or quiet speech may be clipped → test silence, normal room noise and phrase onsets, then tune the threshold.
- Long speech may split mid-word → measure omissions at the 10-second boundary. Add overlap only if tests justify a deduplication strategy.
- Cold loading and decoding speed vary → measure model load separately. For ten short phrases report median and worst end-of-speech to printed-text delay, including the pause. Aim for a warm median under two seconds as an initial benchmark, without claiming measured performance.
- Microphone access and hardware differ → document macOS permission recovery and selection of an external input on the Studio. Report only devices actually tested.

## Migration Plan

Install uv and use its managed Python 3.12 without replacing the system interpreter. Sync the locked project, prepare the model separately and run offline pytest before an opt-in microphone check. A second Mac can reuse the lockfile and download the same model. There is no persistent service or schema to migrate. Stop the process to release audio resources.
