# Whisper benchmark results

## Recommendation

Keep multilingual small as the live default on the M3. Use fixed French for
a French-only session. It matched all seven French commands and had the
shortest median offline decode time. For mixed-language use, small in automatic
mode had the same total command hits as each larger model (11 of 14) and
a lower median latency. Keep Turbo as a candidate for general conversation
or for English-heavy use.

## Measurements

The owner accepted 22 unique takes on the MacBook Pro, including the added
“viens ici” and “come here” pair. Each language contributed seven commands
and four conversational phrases. Each of the six runs processed all 22 clips
after a separate warm-up. The saved report’s dataset fingerprint matched the
accepted set and all 132 scores were checked against the prompt references.

| Model | Mode | FR hits | FR WER | EN hits | EN WER | Load ms | First ms | Median ms | Worst ms | Peak MLX MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | Auto | 6/7 | 15.9% | 5/7 | 7.0% | 1279 | 649 | 389 | 461 | 1170 |
| Small | Fixed | 7/7 | 13.6% | 6/7 | 2.3% | 962 | 383 | 229 | 326 | 1169 |
| Large-v3-turbo | Auto | 4/7 | 11.4% | 7/7 | 0.0% | 1410 | 2983 | 1841 | 1966 | 2040 |
| Large-v3-turbo | Fixed | 4/7 | 11.4% | 7/7 | 0.0% | 1578 | 1142 | 951 | 1025 | 2040 |
| Large-v3 | Auto | 5/7 | 13.6% | 6/7 | 4.7% | 2614 | 2947 | 2279 | 2542 | 3442 |
| Large-v3 | Fixed | 5/7 | 13.6% | 7/7 | 0.0% | 2446 | 1482 | 1275 | 1509 | 3441 |

The host was an Apple M3 with 16 GiB on macOS 15.7.9, Python 3.12.16,
MLX 0.33.0 and mlx-whisper 0.4.3. Fixed mode supplies the correct language
for each clip. It assumes information unavailable in a mixed-language live
session. WER covers all 44 French and 43 English reference words. Median
and worst times exclude loading, warm-up, recording, endpoint detection
and resampling. Peak allocation covers MLX only.

## What the scores mean

- Turbo's three French command misses were verb homophones (dis/dit twice
  and viens/vient). Both larger models retained the French yes and no words.
  Exact matches penalize spelling even when a human would infer the command.
- Small struggled with the dance prompt in both languages in automatic mode.
  Fixed French recovered the French command. Both larger models improved
  overall English accuracy. Large-v3 missed the English negative command in
  automatic mode, which small had matched.
- The Studio was not tested. Use a fresh set of takes to check generalization
  and repeat the comparison on the deployment Mac before choosing a different
  model or investing in fine-tuning.

The CLI default remains small with automatic language detection. Private
recordings, the manifest and detailed transcript report remain outside Git.
No robot connection or command execution was involved.
