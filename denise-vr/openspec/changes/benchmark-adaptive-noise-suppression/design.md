# Design

## Context

The private library contains three validated 22-prompt Mac speech sessions and two 15-second noise takes per pilot condition. Speech clips last 2.10–5.22 seconds. The walking recordings begin with roughly one to two quiet seconds. The recorder stores stationary or walking motion. Typical pace comes from the owner's session assignments. Keep room, surface and pace assumptions visible until confirmed.

## Goals / Non-Goals

Isolate the filter's effect on Whisper using a repeatable offline comparison. The filter sees the noisy stream only. Neither the live detector nor its phrase release rules decide which examples reach Whisper. Do not introduce an additional runtime, train a model, tune on the evaluation clips, make latency claims about the Studio receiver or change live defaults.

## Decisions

### Use explicit private sources

Proposed invocation from the repository root after the existing model setup on either Mac

```sh
uv run --offline --extra silero denise-vr benchmark suppression \
  --speech owner-01 --speech owner-02 --speech owner-03 \
  --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

Reuse the private benchmark session reader and prompt validation, acoustic noise selection, Silero verification and pinned Turbo preflight. Require at least one distinct complete speech session, exactly one session per noise label and two distinct usable noise takes per condition with a common background. Reject mismatched motion, duplicate evidence, digital silence and full-scale source noise. Keep arrival-gap warnings. Timing gaps cannot establish loss or live latency. The original walking minute with unknown pace stays out of this paired comparison.

### Construct one mixture per clip and condition

Version the following starting choices. Equalizing noise power across conditions would discard the measured level difference between stationary and walking.

- Work in floating point at the existing decoder rate of 16 kHz, using the project resampling path. Set each whole Mac clip to −60 dBFS RMS once across conditions. This is an initial test level inspired by earlier face-microphone measurements. The level includes any pauses in the recorded clip. It is not a distance calibration.
- Use the final 12 seconds of each noise take to avoid the initial quiet lead-in. Assign alternating takes by the fixed prompt order, reversing assignment on each successive pair of French and English prompts so each language uses both takes. Derive a repeatable offset within the available span from the speech session digest and prompt ID using SHA-256. Use the same take number and relative offset across conditions. Keep natural turns. Never loop a short clip.
- Leave the recorded noise level intact. Mix one second of noise before the utterance and one second after. Calculate achieved SNR from the separate component powers over the embedded clip interval for reporting only. Preserve source hashes, sample coordinates, gain, mixture checksum and version in a canonical sorted selection record. Reject clipped inputs to the decoder, invalid values and unusable intervals. Do not write intermediate WAVs.
- Feed the complete identical time window to each arm. The reference uses the original mixture. The candidate receives a separate copy. A fixed decode window avoids conflating suppression with endpoint detection and avoids losing manually stopped clips that lack a final quiet pause.

### Use a conservative adaptive spectral gain

Use the local Silero model on successive 512-sample frames of the unfiltered 16 kHz mixture with its existing recurrent state and context. Reset before each example. Pass only the mixture to the processor. Never use clean source timing, the known noise lead-in, label or reference text to update the estimator.

Start with a 512-sample Hann transform and 256-sample hop, overlap-add reconstruction and original phase. Align each analysis window with every Silero frame it overlaps. Permit updates only after consecutive confident noise frames (probability below 0.20 for at least 160 ms). Freeze on all other frames, including uncertain and incomplete tail frames. Buffer only until the covering decisions are available. Use a running mean of the first five eligible spectra to initialize, then an exponential average with a 0.5-second time constant. Use unity gain until initialized.

Subtract the estimated noise power from the observed power per bin, flooring the power ratio at 0.25 before taking its square root. Bound amplitude gains between 0.5 and 1 and smooth over adjacent bins and time. Protect zero-power bins against division errors. Normalize the overlap weights, remove any transform padding and preserve exact length and alignment. Test unity reconstruction and boundary impulses. Record settings, update counts, inactivity and processing cost. If the mixed audio fools Silero, the estimate may absorb speech. Keep those examples in the scores.

### Pair the decodes and count regressions

Prepare and warm up local multilingual FP16 Turbo once. Use automatic language selection and existing decoding options including repetition handling. Reset the MLX seed immediately before each arm using the same seed for a pair. Use seeds 42–46 and alternate which arm runs first across pairs to reduce timing bias. Observe retries with the existing benchmark instrumentation. Keep the mixtures fixed across seeds. The three-session run covers 66 unique utterances, 198 mixtures, 990 paired trials and 1,980 scored decodes. Repeated seeds are not independent recordings.

Reuse the existing normalization, French equivalents and word-edit scoring. Compare exact and equivalent gains, losses, retained and missed commands by matched session, prompt, condition and seed. Include empty output. Compute per-seed WER across all words including conversational prompts. Report counts, denominators, mean and variation by language, condition and session. Show distinct affected prompts separately from trial counts. Measure filter work including Silero separately from synchronized decoder calls, reporting median and p95 with counts. Exclude warm-up.

Validate the full expected result matrix before atomic publication of a new private JSON report in the alphabetically first speech session. Record software and model identities, host, options, prompt and equivalence versions, source selection, aggregate scores and private trial details. Print aggregates only.

### Decide whether to advance

Compare equivalent command hits on walking clips first. Show both walking paces separately, stationary losses, per-language WER changes and variation across seeds and sessions. Flag any stationary regression. If effects are inconsistent, gains trade away stationary accuracy or one language consistently loses commands, report that uncertainty before pursuing a live trial. A promising result justifies a separately authorized test on matched French and English speech through Denise. Keep the unprocessed path unchanged.

## Risks / Trade-offs

- Synthetic addition omits microphone coloration, reverberation and interactions between voice and vibration. Report achieved SNR and avoid claims about real command accuracy.
- Six noise takes provide limited independent evidence. Several prompts will reuse overlapping noise. Report the true number of sources and reserve new recordings for confirmation.
- Endpoints are deliberately held fixed. This test cannot tell whether detection loses commands. Evaluate detection separately on real speech.
- Five seeds increase runtime. Verify the pipeline on fixtures and a single complete speech session before running the full evaluation.

## Migration Plan

Add a separate CLI path and private report format. No changes to existing captures, model files, session schemas or live defaults are required. Removing the new reports leaves all original inputs available.
