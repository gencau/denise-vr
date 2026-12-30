# Whisper repeatability on the M3 MacBook Pro

## Finding

Every transcript matched the earlier single-run result for the same recording, model and language mode, including the original wording and punctuation. None of the 660 scored observations used a positive-temperature retry. Whisper used greedy decoding throughout, so changing seeds did not exercise stochastic
fallback. Every accuracy and word error rate had a sample standard deviation of 0.0 percentage points across the five trials.

The experiment tested 22 distinct recordings from one owner. Repetition measured stability on those inputs. It supplies no new evidence about pronunciation, speaker, distance or background noise.

## Recognition

Hits below are per seed. Each language has seven commands and four conversational clips. WER covers all eleven clips. Equivalent scoring accepts the three frozen French verb variants while preserving exact scores and WER. English uses the same criteria for both command scores.

| Model | Mode | French exact | French equivalent | English hits | French WER | English WER | Equivalent total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | Auto | 6/7 | 6/7 | 5/7 | 15.9% | 7.0% | 11/14 |
| Small | Fixed | 7/7 | 7/7 | 6/7 | 13.6% | 2.3% | 13/14 |
| Large-v3-turbo | Auto | 4/7 | 7/7 | 7/7 | 11.4% | 0.0% | 14/14 |
| Large-v3-turbo | Fixed | 4/7 | 7/7 | 7/7 | 11.4% | 0.0% | 14/14 |
| Large-v3 | Auto | 5/7 | 7/7 | 6/7 | 13.6% | 4.7% | 13/14 |
| Large-v3 | Fixed | 5/7 | 7/7 | 7/7 | 13.6% | 0.0% | 14/14 |

## Warm offline latency

Milliseconds, pooled across five trials. Each model and mode has 70 command observations and 110 observations across all clips. The nearest-rank 95th percentile excludes loading, the separate warm-up, resampling and the microphone pause, as does the median.

| Model | Mode | Command median | Command p95 | All median | All p95 |
| --- | --- | ---: | ---: | ---: | ---: |
| Small | Auto | 373 | 388 | 378 | 418 |
| Small | Fixed | 212 | 219 | 215 | 253 |
| Large-v3-turbo | Auto | 1,823 | 1,835 | 1,827 | 1,864 |
| Large-v3-turbo | Fixed | 935 | 950 | 940 | 981 |
| Large-v3 | Auto | 2,274 | 2,348 | 2,297 | 2,583 |
| Large-v3 | Fixed | 1,260 | 1,307 | 1,274 | 1,516 |

## Recommendation

Turbo is the strongest mixed-language candidate under the approved equivalence rules. In automatic mode it matched three more commands than small and added about 1.45 seconds to median offline command decoding. All three models had 11/14 exact matches in automatic mode. Turbo's advantage on these commands
depends on accepting the homophones found in this same dataset.

For a French-only session, small with French fixed matched all seven commands exactly. Fixed mode supplies each clip's known language in advance. The live default remains small with automatic detection.

Evaluate the frozen rules on fresh sessions before changing defaults or fine-tuning. The existing recorder can capture a different pace and a different microphone distance separately. The Mac Studio remains untested.

## Verification

The experiment used seeds 42 through 46 on an Apple M3 with 16 GiB, macOS 15.7.9, Python 3.12.16, MLX 0.33.0 and mlx-whisper 0.4.3. An independent check verified the 30 trial identities and their order, every prompt ID, retry observations, command scores, WER, agreement and latency statistics.
The recording and model fingerprints matched the earlier report. Original files and live settings retained their checksums. Only the new private JSON report was added to the session directory outside Git. No microphone or robot connection was used.
