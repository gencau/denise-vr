# Design

## Context

The existing acoustic commands read 48 kHz mono PCM16 in 960-sample blocks. The RMS detector currently runs before conversion to 16 kHz. Capture metadata and receiver timing validation use 20 ms block boundaries. The separate `integrate-denise-microphone` change owns the transport, recording permissions and baseline evaluation.

The exploratory trial used Silero VAD 6.3 with ONNX Runtime 1.32.0 on the MacBook CPU. It evaluated whole clips. Its result is a reference for validating streaming behavior. It does not establish recognition accuracy on Denise.

## Goals / Non-Goals

Determine whether local speech detection can reject walking noise without losing quiet bilingual commands. Change only the acoustic path and keep FP16 Turbo, source samples, transport and scoring fixed. Defer automatic detector selection, gain, filtering, audio enhancement and robot control.

## Decisions

### Make selection explicit

Add `--detector rms|silero` to `acoustic check`, `listen`, `record` and `replay`. Capture defaults to RMS. Replay defaults to the recorded detector. Resolve an omitted detector after loading replay metadata. Preserve the existing `--threshold` option for RMS, including explicit replay overrides. Reject it with Silero. Use fixed, versioned Silero parameters for the first comparison to keep results reproducible.

Show the effective detector and parameters. Checks retain raw level and delivery diagnostics and add detector-specific counts. Keep the existing SSH target, shared-session and buffer controls unchanged. Prepare the selected detector before opening any remote input. Replay and marking must never open SSH.

### Keep inference local and optional

Add a locked optional CPU ONNX Runtime dependency through uv. Start with the tested 1.32.0 release. Load the model directly with NumPy and ONNX Runtime so RMS users need no additional runtime and the acoustic CLI avoids importing PyTorch. Use a separate documented preparation step to extract `silero_vad/data/silero_vad.onnx` from the pinned [Silero VAD 6.3 distribution](https://pypi.org/project/silero-vad/6.3/) into ignored `models/silero-vad/`. Verify the model against the SHA-256 of the trial file.

```text
f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31
```

Validate the expected inputs, outputs and a silent test frame, then reset. Missing files, runtime errors or a digest mismatch must stop the selected run. No on-demand download, silent detector fallback or reliance on a temporary installation.

### Share one segmentation path

Use a small acoustic adapter around the existing RMS segmenter and a Silero implementation. Feed the same ordered 20 ms blocks to diagnostics, live capture, recording and offline replay. Emit source intervals, cap status and an unfinished flag. Keep only bounded audio history during listening. Use sample counts for segmentation, so SSH arrival bursts cannot change the result.

For Silero, use a continuous anti-aliased 48 to 16 kHz resampler with retained filter state and known delay. Carry leftover samples between calls. Each 20 ms block supplies 320 samples at 16 kHz. Consume 512 new samples per model call with 64 samples of prior context and the prior recurrent state. Follow the pinned wrapper’s input contract. Never run the amplitude gate first. Preserve raw PCM for storage and use the existing phrase resampling path for Whisper to isolate the detector change.

Start a candidate at probability 0.5, use 0.35 for release, require at least 250 ms of speech and end after 600 ms of quiet. Retain up to 200 ms of pre-roll and the ten-second cap. Compare durations on the sample clock, rounding up to complete model frames. Map decisions back to original sample coordinates with delay compensation, rounding outward to captured 20 ms boundaries. Clamp to available samples and the previous emitted end to prevent overlaps. Keep capped phrases distinct from incomplete tails. Do not fabricate trailing silence to close an interval. Discard pending audio on failure. Reset all state between takes.

### Keep paired results interpretable

Version new session metadata and store detector type, settings, preprocessing version and applicable model digest and runtime. Read existing version 1 sessions as RMS with the stored threshold and original buffer profile. Preserve old manifests on read and keep compatible RMS resumption available. Reject mixed settings on resume. Marking and integrity checks require no detector installation.

Run replay twice with explicit detector choices against one session. Preserve identical PCM, annotations, prompt IDs, decoding options and French equivalence rules. Produce separate private reports with the same dataset fingerprint, distinct capture and replay configurations and clearly labelled timings. Do not count manually marked control decodes as automatic triggers. Capture-side receiver latency belongs to the detector that actually ran live. Measure offline detector work separately from Whisper decoding. Avoid attributing a faster replay to lower live latency.

## Risks / Trade-offs

- A detector can reject all noise by also missing speech. Check missed detections, fragmentation, exact and equivalent command hits and WER separately for French and English.
- Whole-clip and streaming boundaries can differ. Verify chunking invariance with fixtures and reproduce the walking trial using the real model. Investigate any differences before recommending a change.
- CPU work can delay capture. Keep the existing overflow diagnostics and invalidate affected takes. Compare Studio median and p95 receiver latency on real live runs.
- One minute of walking is limited evidence. Preserve the full-scale transient in take 2 and include it in the results. Track additional surfaces and distances separately.

## Migration Plan

Ship opt-in selection with RMS unchanged. Replay the four existing walking takes from private storage outside Git. Aim for zero false transcripts and zero capped noise phrases on that minute. Validate paired 1 m stationary and walking speech through Denise with owner participation. Review detection losses, command regressions and response time before making a separate decision on defaults. Use `--detector rms` to return to the baseline without rewriting data.
