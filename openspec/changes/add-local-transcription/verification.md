# Local transcription verification

## Controlled speech on the M3 MacBook Pro

Python 3.12.16, mlx-whisper 0.4.3 and the MLX multilingual small checkpoint.
The test used macOS Amélie (fr_CA) and Samantha (en_US) at 48 kHz, 16-bit
mono. Each synthetic utterance passed through the application’s segmenter
and resampler. The Python test harness blocked socket connections and DNS
during inference. Each clip produced one segment. The fixed run selected
the known source language for each clip.

| Spoken input | Automatic | Fixed |
| --- | --- | --- |
| Il fait frette à matin. | Il fait fret à matin. | Il fait fret à matin. |
| It's cold this morning. | It's cold this morning. | It's cold this morning. |
| Denise, dis oui. | Denise, dis-oui ! | Denise, dis-oui ! |
| Denise, say yes. | Denise, say yes! | Denise, say yes! |
| Denise, assis. | Denise, à si ! | Denise, à si ! |
| Denise, sit down. | Denise, sit down ! | Denise, sit down ! |
| Denise, danse. | Denise, dance ! | Denise, danse ! |
| Denise, dance. | Denise, dance ! | Denise, dance ! |
| Denise, est-ce que tu m'aimes ? | Denise, est-ce que tu m'aimes ? | Denise, est-ce que tu m'aimes ? |
| Denise, do you love me? | Denise, do you love me? | Denise, do you love me? |

Model preparation took 0.77 s after importing the audio pipeline. First
decode took 0.63 s. The following timings cover ten warm clips per mode,
from resampling a complete segment through printing the result.

| Mode | Median | Slowest | Estimated median including 600 ms pause |
| --- | ---: | ---: | ---: |
| Automatic | 386 ms | 509 ms | 986 ms |
| Fixed | 223 ms | 330 ms | 823 ms |

The estimate excludes device buffering and queue delays. It is not a
measurement of live microphone latency. These are development samples used
to compare prompts. They cannot establish accuracy on other voices.

The spelling hint improved recognition of the name. Fixed French corrected
the language of “danse”. Neither mode reliably spelled “assis” or “frette”.

## Live microphone checks with the owner

Both sessions used the MacBook Pro Microphone at 48 kHz, automatic language
selection and the default threshold. Observations compare prompts with the
resulting text. No live audio was retained to verify exact wording.

| Check | First run | Retest |
| --- | --- | --- |
| Input and readiness | Pass | Pass |
| Quiet start | Fail, two stray lines | Pass, no stray opening text observed |
| Québec French | Mixed, recognizable opening phrase with a spelling error and an incorrect name | Failed exact wording on both French prompts, including “Denise Dwi” for “Denise, dis oui” |
| English | Pass on both prompts | Pass on both prompts |
| Continuous input | Failed on counting with runaway repetition | Multiple lines during natural speech, no runaway repetition observed. Accuracy unverified |
| Ctrl-C | Pass, exited 130 without traceback | Pass, exited 130 without traceback |

Between runs the application gained a short bilingual name hint, a 60 ms
minimum of above-threshold sound, stricter silence handling and retries for
repetition. The retest used different long-form speech. It does not prove
counting is fixed. Automated checks separately cover the ten-second cut
and rejection of repetitive output after retries.

The Studio and fixed languages on a live microphone remain untested.
Do not use these transcripts as movement authorization.
