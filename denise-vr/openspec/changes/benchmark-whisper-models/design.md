# Design

## Context

The [first live check](../add-local-transcription/verification.md) exposed French errors and retained no microphone audio. The synthetic examples helped tune the spelling hint, so they cannot establish accuracy for the owner. Small is the only checkpoint installed on the development Mac. The current CLI routes every command to the live listener, and the locked MLX Whisper loader caches one model per process.

## Goals / Non-Goals

Measure the effect of checkpoint and language mode while keeping the speaker, samples and decoding policy constant. Preserve the no-storage contract of `transcribe`. Exclude training, matching text to actions, automatic model selection and changes to live inference. This comparison measures decoding after a phrase is available. It does not measure microphone endpoint detection.

## Decisions

### Collect one reusable set

Add two explicit subcommands, shown here with an example session name.

```sh
uv run --offline denise-vr benchmark record owner-01
uv run --offline denise-vr benchmark run owner-01
```

Route them separately from `transcribe`. Use a fixed local data root under `~/Library/Application Support/denise-vr/benchmarks/`. Restrict session IDs to simple names, reject path escapes and Git worktree destinations, and use owner-only permissions. Keep accepted WAVs, a manifest and dated reports together. Document the path and how to remove a session. A Git ignore rule alone would still leave private data in the checkout.

Ship a versioned text-only prompt list with 22 items. Use seven short commands and four conversational phrases per language. Include “assis”, “debout”, “dis oui”, “dis non”, “suis-moi”, “danse” and “viens ici” addressed to Denise, their English counterparts, “Il fait frette à matin” and speech without the name. Alternate languages. The owner should speak naturally, in one quiet setting with a consistent microphone distance.

Show the prompt, retention notice and location before recording. Require an explicit start for each take. Reuse the input selection, permission check and blocking reads from `audio.py`, with a recording-specific status line. Bound each take at ten seconds. Let the owner stop manually so a pause inside a phrase does not truncate the test. Close input before the accept, retry or quit decision. Check for silence and overflow in memory. Save only accepted mono PCM16 WAVs with their native rate. Update the manifest atomically, resume from confirmed entries and never replace accepted data. Store prompt version, clip ID, relative filename, language, category, reference, rate and content digest. No recording is needed to run automated tests.

### Compare six independent runs

Validate the manifest against the frozen prompt list, clip contents and model files first. Convert each WAV to mono float32 at 16 kHz using `at_16khz` once before scoring. Replay whole accepted clips to avoid measuring segmentation errors as model errors. Feed identical arrays to each worker. The reference text stays in the scoring process. Only fixed mode receives a language hint.

Prepare weights separately under `models/` using the existing download workflow. Each directory needs `config.json` and the following file.

| MLX checkpoint | Weights |
| --- | --- |
| [whisper-small-mlx](https://huggingface.co/mlx-community/whisper-small-mlx/tree/main) | `weights.npz` |
| [whisper-large-v3-turbo](https://huggingface.co/mlx-community/whisper-large-v3-turbo/tree/main) | `weights.safetensors` |
| [whisper-large-v3-mlx](https://huggingface.co/mlx-community/whisper-large-v3-mlx/tree/main) | `weights.npz` |

Run one freshly spawned Python worker per model and mode, sequentially. This keeps the 16 GB MacBook from holding three models and isolates MLX peaks from cached models. Reuse `recognition.prepare` and the live prompt, fallback temperatures and repetition guard. For fixed mode, prepare French and English callables sharing the cached model. Use a recorded random seed for retries. Avoid tuning the prompt using the expected answers.

### Measure and interpret the results

- Use a monotonic timer with MLX synchronization around preparation and decoding. Time a separate first decode of the same first clip, then score every clip once, including that clip. Exclude warm-up from accuracy and warm latency. Measure [peak MLX bytes](https://ml-explore.github.io/mlx/build/html/python/_autosummary/mlx.core.get_peak_memory.html) from before loading until the last decode. Label this as MLX allocation, distinct from system RAM.
- Normalize both texts to Unicode NFC, case-fold, replace punctuation including apostrophes and hyphens with spaces, and split on whitespace. Preserve accents and word order. Keep raw text in the private report. Compute corpus word error rate as summed word-level edit distances divided by summed reference word counts. An empty hypothesis loses every reference word. Count a command hit only for equal token lists.
- Write versioned JSON atomically after all six runs succeed. Include host chip and RAM, OS, Python and dependency versions, checkpoint and corpus fingerprints, mode, prompt, options, seed, per-clip results and grouped metrics. Print a compact comparison with a report path. Keep the raw reports private.
- Start the review with French command hits in automatic mode. Inspect errors on “oui” and “non”, check English regressions and compare warm latency and memory on the same host. Fixed mode estimates how much language selection matters when the source language is known. Leave the default unchanged pending review.

## Risks / Trade-offs

- Twenty-two utterances from one speaker are a small sample. Report counts and inspect individual misses. Use a fresh session for close results or after tuning.
- A dropped or failed decode could inflate accuracy. Score empty outputs as misses and fail incomplete runs explicitly.
- Device and thermal conditions affect timing. Record the host and repeat close comparisons under similar load. Label any Mac without measurements as untested.

## Migration Plan

This is additive. No existing configuration or stored audio needs migration. The owner can stop using the benchmark and remove its private session directory and optional checkpoints independently of live transcription.
