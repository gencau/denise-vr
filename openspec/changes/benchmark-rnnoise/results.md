# RNNoise on the M4 Max Studio

31 December 2026 · [Protocol and commands](../../../ACOUSTICS.md#rnnoise-benchmark-on-the-studio)

**Keep the raw path.** RNNoise lost stationary commands in all three sessions.
While walking it recovered nine command cases and lost ten against raw audio.
No live settings changed.

## Evidence checks

| Run | Selection prefix | Clips | Mixtures | Triples | Decodes | Timed work |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Pilot | `d691e0855dca` | 22 | 66 | 330 | 990 | 6.93 min |
| Full | `64ec226ae7f2` | 66 | 198 | 990 | 2,970 | 21.38 min |

Both selections matched the corresponding adaptive benchmark sources, raw
mixture hashes, FP16 Turbo identity and decoding settings. Checked the RNNoise
pins, six distinct noise takes, levels, 960-sample delay compensation, frame
counts and complete trial matrices. Recomputing scores from trial text
reproduced both summaries. The copies are owner-only and ignored by Git.

The pilot is a subset of the full run. Its 66 shared mixtures matched on
all three audio hashes and normalized transcripts. Pilot equivalent command
hits out of 14 were 13 → 11 stationary, 3 → 4 slow and 2 → 2 fast from raw
to RNNoise. The apparent gain at slow pace disappeared on the larger set.

## Full results

Seeds 42–46 produced identical normalized outputs within each input path.
Count each command recording once per condition. Each language has 21
commands. Hits allow the existing French equivalents. Word error rate
(WER) includes conversation. Inserted words can push WER above 100%.

| Condition | Language | Hits raw / converted / RNNoise | RNNoise gains / losses vs raw | Gains / losses vs converted | WER raw / converted / RNNoise |
| --- | --- | --- | --- | --- | --- |
| Stationary | French | 19 / 19 / 15 | +0 / −4 | +0 / −4 | 21.2% / 21.2% / 26.5% |
| Stationary | English | 20 / 20 / 19 | +1 / −2 | +1 / −2 | 1.6% / 1.6% / 3.1% |
| Slow | French | 3 / 3 / 0 | +0 / −3 | +0 / −3 | 84.1% / 84.1% / 102.3% |
| Slow | English | 9 / 9 / 11 | +5 / −3 | +5 / −3 | 42.6% / 42.6% / 35.7% |
| Fast | French | 0 / 0 / 0 | +0 / −0 | +0 / −0 | 103.8% / 97.7% / 99.2% |
| Fast | English | 10 / 10 / 10 | +4 / −4 | +4 / −4 | 41.1% / 41.1% / 48.8% |

Slow English net changes by session were +2, −1 and +1. Fast English conversion
alone traded one correct case for another. Stationary conversion preserved all
command outcomes. Exact hits across languages (raw / converted / RNNoise)
were 32 / 32 / 29 stationary, 11 / 11 / 11 slow and 10 / 10 / 10 fast.
Only conversion alone returned empty output, on one fast French clip across
all five seeds. Neither raw nor RNNoise returned an empty transcript.

As a separate check for future command mapping, the first normalized word
was “Denise” on 41 → 41 stationary, 28 → 27 slow and 30 → 21 fast commands
out of 42 from raw to RNNoise. These were prompted clips. This check says
nothing about false wake-ups in household audio.

## Processing costs

Times are median / p95 in milliseconds. Conversion and suppression are
measured once per mixture (66 per condition), decoding per input path
and language (165 calls per cell). Timed work sums processing and decoding
and excludes warm-up and setup.

| Condition | Conversion | RNNoise | French decode raw / converted / RNNoise (median, p95) | English decode raw / converted / RNNoise (median, p95) |
| --- | --- | --- | --- | --- |
| Stationary | 3.9 / 4.8 | 209 / 237 | (404, 414) / (404, 414) / (404, 413) | (404, 408) / (403, 407) / (403, 408) |
| Slow | 3.8 / 4.6 | 210 / 239 | (405, 940) / (405, 415) / (403, 415) | (404, 409) / (404, 409) / (404, 408) |
| Fast | 3.8 / 4.4 | 210 / 240 | (404, 1448) / (404, 936) / (403, 411) | (403, 409) / (404, 409) / (403, 409) |

Median mixture duration was 4.71 seconds. Median paired changes in whole-window
RMS were −0.46 dB stationary, −10.12 dB slow and −10.88 dB fast. These levels
combine speech and noise. They cannot quantify how much speech survived.

## Decision and limits

Keep the original input for the first stationary dry-run mapping trial. Test
the planned noise dictionary separately, learning patterns from one take per
condition and testing on the other, then swapping. The synthetic walking
mixtures ranged from −10.3 to −5.2 dB SNR. Six shared noise takes, Mac speech
at an experimental level and fixed decoder windows cannot establish native
microphone accuracy, detection failures, household false activations or live
latency. Measure those separately in owner-initiated sessions.
