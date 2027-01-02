# English intent validation · synthetic-v2

**Use the combined scorer for observation only.** It recognized all 14
familiar commands at its offline cutoff. The [first pilot](RESULTS.md) missed
all 12 of its bare commands. V2 trains on these phrases, so this measures a
regression on known inputs. It cannot predict household accuracy.

## What changed

The [training recipe](denise_nlu/usage.py) gives requests and negatives equal
total weight. Within requests, bare commands receive 65%, variants with up to
two surrounding words 25%, and longer wording 10%. Those are starting
assumptions about use. TF-IDF still sees each training document once.
The dictionary examples include plain `come` and the conversational
`do you love me`. The latter has its own examples with and without a question
mark. The interpreter's dictionary and decisions are independent.

There are 369 training examples, 171 validation examples and 340 test attempts.
To choose a cutoff, score each bare training phrase with a temporary model
that excludes its whole intent. Combine those predictions with validation
scores for short and longer expressions and negatives. Minimize the sum of
the weighted request miss rate and the negative false-accept rate over
0.01–1.00 in steps of 0.01. Break ties by fewer false accepts, then proximity
to 0.50. No test rows enter that calculation. In each outer holdout, the
reserved intent is absent from all training and threshold selection.

## Scores from the native combined model

| Post-wake text | V1 | V2 |
| --- | ---: | ---: |
| sit | 0.287 | 0.859 |
| sit down | 0.293 | 0.799 |
| please sit down | 0.780 | 0.830 |
| don't sit down | 0.096 | 0.233 |
| should I sit down? | 0.112 | 0.148 |

Scores are uncalibrated. A score of 0.799 does not imply 79.9% real-world
accuracy. The C++ scorer loads the model once and returns a score. Only
the offline simulation uses the cutoffs and vetoes below.

## Synthetic results

Bare checks are separate from the 340 held-out attempts. The final bare
column tests each intent with all its aliases removed from the experiment.
The 67 short and 52 longer requests have dictionary hits and new wording.
Seven additional requests have no candidate and count as misses for every
method. Four of 214 negatives bypass scoring.

| Method | Cutoff | Familiar bare /14 | Short /67 | Longer /52 | Misses /126 | False accepts /214 | Held-out bare /14 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Exact | — | 14 | 0 | 0 | 126 | 0 | — |
| Full | 0.68 | 14 | 67 | 37 | 22 | 26 | 2 |
| Masked | 0.50 | 14 | 65 | 52 | 9 | 26 | 14 |
| Combined | 0.60 | 14 | 67 | 52 | 7 | 28 | 13 |

All three primary models scored all 329 candidates. On the same 191
non-bare test attempts from v1, the combined simulation went from 12 to
60 accepted requests out of 67 and from 0 to 25 false accepts out of 124.
Both the trained model and the cutoff changed. The reused challenge cases
are useful for comparison, and the repeated templates across commands make
the counts highly correlated.

The v2 combined **score alone** crossed 0.60 on 41 of 210 candidate
negatives. Simulated negation and connector vetoes reduced that to 28.
Thirteen involved reported speech such as “they told me to sit down”.
Another 13 were repetition modifiers such as “sit down twice”. The original
stress labels still count them as unsupported. Unseen words like “twice”
can disappear from the feature vector, leaving the bare command's score.
The other two involved “I was going to …” and “you said …”.

The generated `artifacts/report.json` contains per-intent results, leave-one-
intent-out comparisons and baseline counts. These are synthetic text tests
only. They do not exercise speech recognition, background noise or the
interpreter's span extraction. The next useful evidence is owner-reviewed
everyday trials. Reuse of private examples for training requires opt-in.

## Local verification

The M3 MacBook Pro passed 33 Python tests. Each model agreed with the C++17
probe on 872 synthetic inputs, with maximum absolute error 4.44 × 10⁻¹⁶.
All three additional boundary checks passed. A repeated export produced
identical files. The original model bytes can be reproduced with `--pilot`.

| Model | Bytes | Load µs | Median µs | p95 µs | Process peak bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 13,247 | 468 | 0.500 | 0.959 | 1,376,256 |
| Masked | 3,548 | 284 | 0.500 | 1.125 | 1,310,720 |
| Combined | 16,906 | 977 | 1.042 | 2.792 | 1,409,024 |

Native timings use the [pilot procedure](RESULTS.md#native-measurements).
Studio and onboard performance remain unmeasured.
