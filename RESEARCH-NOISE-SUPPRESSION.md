# Noise suppression for speech recognition on Denise

Research review · 31 December 2026

**Recommendation.** Keep the unfiltered audio as the reference for FP16
Whisper Turbo on the Studio. The best use of Denise’s existing recordings
is to test whether a small library of her own walking sounds can recover
commands. Compare against a pretrained neural suppressor before investing
in training. The deciding evidence will be paired results on speech
recorded through Denise while she walks.

## What Denise’s benchmark tells us

The [capture command](src/denise_vr/acoustic/stream.py) delivers one 48 kHz
PCM16 channel. This describes the stream and makes no assumption about
physical microphone count. The [offline benchmark](ACOUSTICS.md#synthetic-motor-noise-benchmark)
mixes 66 Mac speech recordings with six real noise takes at 16 kHz.
Speech is set to −60 dBFS over each clip including pauses. This cannot
establish what a speaker at one metre sounds like through Denise.

| Condition | Mixture SNR | Raw commands correct | Adaptive filter | French, raw → filtered | English, raw → filtered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stationary | +14.7 to +15.3 dB | 39/42 | 39/42 | 19 → 19 | 20 → 20 |
| Slow walking | −8.8 to −5.3 dB | 12/42 | 8/42 | 3 → 1 | 9 → 7 |
| Fast walking | −10.3 to −5.2 dB | 10/42 | 9/42 | 0 → 0 | 10 → 9 |

Source for these figures and the frame analysis below is the private
summary `suppression-summary-64ec226ae7f2.html`. Scores accept the existing
command equivalents. Each language has 21 commands per condition. The
five seeds gave the same scores on the same recordings, so each clip
counts once. The filter lost five walking cases and recovered none.
French at fast pace was already at zero, so unchanged accuracy there
offers little reassurance.

The [adaptive filter](src/denise_vr/benchmark/suppression_filter.py)
updates its noise estimate when Silero is confident speech is absent.
Of the frames Silero marked as speech on the clean clips, 0.04% qualified
for noise estimation after adding stationary noise, 5.84% at slow pace
and 8.34% at fast pace. One possible explanation is that the estimator
learns parts of the voice as noise. Silero supplied the speech labels.
We lack independent annotations to establish why a command was lost.

## What moving-robot studies measured

Robotics researchers call the sound a robot makes itself *ego-noise*.
The closest match to [Denise’s mono audio stream](src/denise_vr/acoustic/stream.py)
is a method that learns recurring sounds from recordings of the robot alone.

**One microphone, audio only.** [Nakadai, Tezuka and Yoshida (2017)](https://www.jstage.jst.go.jp/article/jrobomech/29/1/29_114/_article/-char/en)
learned a dictionary of noise spectra from motion recordings. They held those
patterns fixed while estimating how much of each pattern appeared alongside
the target sound. On two humanoid robots this approach improved both
signal-to-noise ratio and speech recognition over a motion-informed template
method. This is direct evidence for trying a robot-specific audio model
without joint data. The study does not establish performance with Whisper or
Denise’s gait. The underlying technique, semi-blind nonnegative matrix
factorization, can represent several recurring sounds with changing
strengths instead of estimating one average noise spectrum.

**The closest walking experiment.** [Shin et al. (2026), sections 4–5 and Table 5](https://www.jask.or.kr/articles/xml/9m09/)
collected 170 Unitree Go2 noise samples across ten site and ground
conditions, six motions and four microphone positions. They observed both
narrow frequency peaks from the drivetrain and brief broadband foot impacts.
That combination makes a single frequency notch a poor starting hypothesis
for walking. Denise’s own [noise pilot](ACOUSTICS.md#motor-noise-pilot)
also shows energy across multiple speech bands. The roughly 3.6 Hz
repetition in her walking recordings describes changes in loudness over
time (private noise profile `b2d833b3b2ca`). It gives us no specific
audio frequency to filter out.

Adding measured robot noise to DeepFilterNet3 training raised mean
predicted intelligibility (STOI) from 0.87 to 0.90 and perceptual quality
(PESQ) from 2.31 to 2.77 relative to training with environmental noise
alone. The authors tested English and Korean mixtures at **+2.5 to
+17.5 dB**. Denise’s synthetic walking range lies entirely below that.
They reported 40 ms of algorithmic delay. Onboard runtime and word errors
were unmeasured. This supports collecting robot-specific noise while
leaving the benefit for Turbo and Québec French open.

**The source of the noise mattered.** In [Ince et al. (2011), Table 1](https://www.honda-ri.de/pubs/pdf/1786.pdf#page=18),
at −5 dB signal-to-noise ratio, isolated-word accuracy during head motion
rose from 37% to 69% with single-channel subtraction using joint position
and velocity. For leg motion, the gain from 50% to 90% required a microphone
array in that experiment. The paper reports no single-channel subtraction
result for legs. The distinction matters when judging walking results.

**Motor signals can help in two different places.**
[A NAO study (2020)](https://link.springer.com/article/10.1186/s13636-020-00178-0)
used similar joint states to favor similar noise patterns when separating
speech from arm noise. The authors evaluated signal distortion, artifacts and
perceptual quality. [A JIBO study (2020), sections 4.1–4.3](https://www.mdpi.com/2076-3417/10/13/4602)
used motor state inside the speech recognizer itself and reduced word error
on English LibriSpeech mixed with robot noise at +5 and +15 dB. That approach
required training the recognizer and left negative signal-to-noise ratios
untested.

**Learning directly from walking.** [Shoda et al. (2026 preprint)](https://arxiv.org/abs/2609.07440)
selected clips dominated by the robot’s own sounds, mixed them with other
sounds and adapted a pretrained separator on bipeds and quadrupeds. Their
goal was to preserve a wide range of environmental sounds. A successful
separator of this kind could still pass nearby conversation or bird calls.

## Why preserve some original audio

[Iwamoto et al.](https://arxiv.org/abs/2201.06685) separated residual
noise from distortion introduced by enhancement. In their experiments
the introduced artifacts caused much of the recognition damage. Adding
some of the original signal back improved recognition on both simulated
and real recordings.

[Shen et al. (Interspeech 2026), Tables 1–2](https://www.isca-archive.org/interspeech_2026/shen26c_interspeech.pdf#page=4)
tested a frozen Whisper Large on real CHiME-4 evaluation recordings.
Lower word error rate (WER) is better.

| Input to the same recognizer | WER |
| --- | ---: |
| Original noisy audio | 6.69% |
| DPARN baseline | 7.56% |
| Authors’ enhancer alone | 6.60% |
| Same enhancer with 20% original audio | 6.42% |
| Same enhancer with learned blend | 6.24% |

The learned blend used the whole utterance. The fixed blend is easier to
try in streaming audio if the two signals are aligned. These results
illustrate the trade-off on a different recognizer and noise distribution.
The best blend for Denise remains unknown.

## What fits an embedded device

| Approach | Evidence and practical use |
| --- | --- |
| [RNNoise](https://github.com/xiph/rnnoise) | [Valin’s design](https://arxiv.org/abs/1709.08243) combines a small neural network that controls frequency-band gains with a pitch filter. The C example takes 48 kHz mono PCM16. A lightweight pretrained comparison for the Studio. |
| [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) | Processes 48 kHz audio and provides delay compensation. [DeepFilterNet2](https://arxiv.org/pdf/2205.05474#page=4) took 0.42 seconds of compute per second of audio on a Raspberry Pi 4. This measures throughput for version 2. The Go2 study used version 3 with custom training. |
| [Espressif ESP-SR NSNet](https://docs.espressif.com/projects/esp-sr/en/latest/nsnet/README.html) | A microcontroller example. Its quantized nsnet2 estimates a spectral mask on 16 kHz frames with a 32 ms step. Useful precedent for a small front end if onboard processing becomes a priority. |

These results establish feasibility on specific platforms. None measures
the cost of running suppression and recognition together on Denise.
The current mono stream also lacks the separate spatial channels needed
for array processing and has no synchronized motor reference. The proposed
audio-only comparison needs no changes to the robot.

## How I would compare the options

1. **Isolate the failure.** On the existing [16 kHz mixtures](src/denise_vr/benchmark/mixtures.py),
   compare raw audio with the same filter allowed to learn only during
   the known one-second noise lead-in. Freeze it for the rest of the clip.
   Recovery of lost commands would justify investigating contamination
   during updates. This controlled diagnostic relies on a known pause
   that live audio cannot guarantee.
2. **Reuse the six takes.** Learn a small, fixed dictionary of noise
   spectra from one take each of stationary, slow and fast. Test only
   mixtures made from the other takes, then swap. Pool the training
   sounds so the algorithm receives no pace label. Keep natural turns
   within each pace. Never use clean speech or the isolated noise from
   the test mixture as filter input. With two takes per condition this
   screens ideas, with limited evidence about other rooms or floors.
3. **Compare a pretrained model.** Try DeepFilterNet3 first given the
   walking study, with RNNoise as a lower-compute alternative. Preserve
   the raw path and try one aligned 80% enhanced / 20% original blend.
   For a 48 kHz model on existing mixtures, include a matched resampling
   control. Upsampling cannot restore missing frequencies. Verify input
   levels, processing delay and clipping. For real captures use the native
   48 kHz signal before downsampling.
4. **Decide on real speech.** In a separately authorized owner session,
   record paired French and English prompts around one metre away,
   stationary and at both walking paces. Replay each saved take through
   every candidate. First keep phrase boundaries identical to isolate
   recognition. Then replay the full stream to measure missed speech,
   false triggers on noise alone, and delay. Report command gains and
   losses by language and pace, WER on all prompts and median and p95
   latency. Keep the raw path unless walking improves consistently
   without losing stationary commands or degrading responsiveness.

For household testing, separate **bird calls and other non-speech** from
**overlapping voices**. The latter requires deciding whom Denise should
listen to. [Google’s VoiceFilter-Lite](https://research.google/blog/improving-on-device-speech-recognition-with-voicefilter-lite/)
used an enrolled speaker’s voice and a 2.2 MB model. Google reported
a 25.1% improvement in WER on overlapping speech. The model operates on
recognizer features.
That is a separate personalization choice, especially if several people
should be able to address Denise.
