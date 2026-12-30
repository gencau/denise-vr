# Design

## Context

The existing repeatability runner schedules three pinned checkpoints in two modes. Its validation expects all three and its workers use the live MLX decoder. The project has three private 22-clip sessions. The M4 Studio is the target for decisions about deployment. The M3 MacBook can verify the workflow independently.

## Goals / Non-Goals

Isolate weight precision as the experimental variable and keep a reproducible comparison for each recording session. Keep the original model roster, reports, TOML defaults and speech decoding policy stable. Defer model switching, alternative runtimes and onboard deployment.

## Decisions

### Derive one candidate locally

Add `denise-vr benchmark prepare-turbo`. Validate the pinned Turbo weights and configuration against their SHA-256 digests. Reuse the local checkpoint to avoid differences in training or conversion history. Choose 4-bit affine MLX quantization with groups of 64 for the first test. A whisper.cpp Q5_0 comparison would change the runtime and require its own baseline.

Follow the [MLX Whisper conversion approach](https://github.com/ml-explore/mlx-examples/blob/main/whisper/convert.py) using the installed loader and local weights. Quantize eligible linear and embedding layers, retain other parameters, and save safetensors and the matching quantization config. Record source and output hashes, settings, converted layer names and package versions in a manifest. Reload through the installed Whisper loader and verify layer coverage, bit width and group size. Publish to ignored `models/whisper-large-v3-turbo-4bit/` only after validation. Reuse verified output on rerun and refuse to overwrite conflicting files.

### Keep the experiment separate

Add `denise-vr benchmark turbo SESSION`. Factor only the model selection and expected configurations out of the existing replay and validation paths. Preserve their original defaults. Extending the original roster would change previous protocols and require unrelated checkpoints.

Validate the session and both checkpoints before replay. Verify loaded precision in the workers outside timed decoding. Use sequential fresh processes, rotating the four variant and mode combinations between seeds. Warm up on the same first clip, reset the seed and score every clip. Use the same decoding settings and retry tracking for both variants. Exclude conversion and integrity checks from performance measurements.

### Interpret paired evidence

Use a versioned private `turbo-*.json` report in each existing session directory. Reuse repeatability scoring and summaries, including the frozen French equivalence list. Pair by prompt ID, mode and seed. For each language and command score, count transitions in each direction and distinct affected prompt IDs. Keep blank outputs as misses. Print only aggregates and the report location.

Summarize warm decode time with the existing median and nearest-rank p95. Keep preparation and first decode separate. Report the maximum worker peak MLX bytes per variant and mode alongside weight bytes. Preserve individual trial measurements. Use automatic mode as the primary comparison for bilingual use. Fixed hints help explain language detection errors.

## Risks / Trade-offs

- Smaller files may have little effect on latency or memory → Measure both on the Studio under comparable load. MLX allocation excludes other process memory. Warm decoding excludes the microphone pause.
- A stable total can hide a lost command → Review paired equivalent losses per session and language alongside exact scores and WER before considering a switch.
- Replaying the same audio limits generalization → Keep sessions separate and distinguish repeated outcomes from unique recordings. Studio results cannot establish onboard feasibility.

## Migration Plan

Document explicit FP16 selection in a root-level `denise-vr.toml` using `model = "models/whisper-large-v3-turbo"` and `language = "auto"`. Pass it to `transcribe` with `--config`. Prepare the candidate once on the Studio and run the comparison separately for `owner-01`, `owner-02` and `owner-03`. Review aggregate results with the owner. No migration or rollback of live settings is needed.
