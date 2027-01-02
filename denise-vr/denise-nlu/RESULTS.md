# English intent validation pilot

This report describes synthetic-v1. See [synthetic-v2](RESULTS-v2.md) for the current model.

**Use scores for observation only.** This first run tests the implementation
and a synthetic classification problem. No household recordings or transcripts
were used. The existing dictionary decisions remain independent.

## Native measurements

The only prepared host available was an Apple M3 MacBook Pro running
macOS 15.7.9 arm64, AppleClang 17.0.0, CMake Release, CPython 3.12.16,
scikit-learn 1.10.0 and NumPy 2.6.0. Reproduce after following the
[offline build and export](README.md) with `--pilot` and
`for m in artifacts/synthetic-v1/*.nlu; do build/nlu_benchmark "$m"; done`.

| Representation | File bytes | Load µs | Median µs | p95 µs | Process peak bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 12,853 | 278 | 0.542 | 1.167 | 1,245,184 |
| Masked | 4,509 | 129 | 0.375 | 0.958 | 1,245,184 |
| Combined | 17,472 | 446 | 0.917 | 2.291 | 1,261,568 |

One process per model, one timed file load, one warmup pass, then 14,000
in-process calls over seven short examples. Timings include feature extraction
and exclude the brain, transcription and transport. Peak resident memory
includes the benchmark and timing samples. Load times may benefit from the
filesystem cache.

All 29 pytest cases and the standalone CTest consumer passed. The three
models agreed with Python on 675 probes each plus three threshold boundary
checks. Maximum absolute difference was 1.33 × 10⁻¹⁵ over weights, linear
outputs and scores. Indices, abstentions and threshold decisions agreed.
All six v1 files passed their original checksum checks.

No Studio run was available. This Mac produced Mach-O arm64 binaries only.
The Linux container daemon was unavailable and there was no local Linux
cross-toolchain. The native library still needs ARM64 Linux build, consumer
and parity runs. These host measurements establish no board resource budget
or deployment support.

## Classification results

The [synthetic corpus](denise_nlu/data.py) uses 12 phrases across seven
intents. There are 348 fitting rows from 29 templates, 132 validation rows
from 11 other templates and 203 test attempts. Test attempts include 16
unseen templates × 12 phrases plus seven requests without a dictionary hit
and four other negatives. Variants of a template are correlated. There are
no real speakers or independent household sessions.

The baseline accepts an exact complete dictionary phrase. The simulated
policy requires one resolved candidate, no veto and a score at or above
the threshold. The offline veto checks explicit negation and compound
connectors. Vetoed examples still receive diagnostic scores. The model
alone never authorizes an action. For each representation, minimize false
accepts, then misses on validation, breaking ties in favor of the highest
threshold on the 0.01–1.00 grid. Freeze it before testing. Scores are
uncalibrated.

| Policy | Cutoff | Correct requests / 79 | Misses / 79 | False accepts / 124 | Candidate coverage | Disagreements with baseline |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Exact baseline | — | 12 | 67 | 0 | — | 0 |
| Full | 0.74 | 16 | 63 | 0 | 192/192 | 28 |
| Masked | 0.86 | 12 | 67 | 0 | 192/192 | 24 |
| Combined | 0.80 | 12 | 67 | 0 | 192/192 | 24 |

Seven misses in every row came from zero hits. Of 192 candidates, 36
had deterministic vetoes. Across the 120 candidate negatives, each model
also had zero false accepts before vetoes at its chosen threshold. The other
four negatives bypassed the model. Eight examples were eligible for future
vocabulary review. No alias was learned or edited.

### Per-intent misses

Each cell counts misses out of the requests in that row. False accepts
were zero for every method in every row. All three primary models scored
every candidate. The last three columns repeat the experiment with that
entire intent excluded from training and threshold selection.

| Intent | Requests | Negatives | Exact | Full | Masked | Both | Held-out full | Held-out masked | Held-out both |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| sit | 13 | 20 | 11 | 10 | 11 | 11 | 7 | 11 | 11 |
| stand | 13 | 20 | 11 | 10 | 11 | 11 | 7 | 11 | 11 |
| yes | 13 | 20 | 11 | 10 | 11 | 11 | 7 | 11 | 10 |
| no | 7 | 10 | 6 | 6 | 6 | 6 | 4 | 6 | 6 |
| follow | 7 | 10 | 6 | 6 | 6 | 6 | 6 | 6 | 6 |
| dance | 13 | 20 | 11 | 10 | 11 | 11 | 7 | 11 | 11 |
| come | 13 | 20 | 11 | 11 | 11 | 11 | 9 | 11 | 11 |
| other | 0 | 4 | — | — | — | — | — | — | — |

Across the seven held-out folds, full text scored 168/192 candidates
and abstained 24 times. Masked and combined both scored 192/192.
The full-text coverage by intent was 26/32 for sit, stand and dance,
29/32 for yes and come, and 16/16 for no and follow. The held-out folds
exclude the four negatives without an intent. See generated
`artifacts/synthetic-v1/report.json` for per-fold thresholds, confusion counts,
split groups and model-only errors.

### Why observation should continue

- The 12 exact bare requests were deliberately in the unseen template set.
  Every classifier missed all 12. All three recognized the 12 variants of
  “can you please … now?”. Full text also recognized four “… for me now”
  variants. The aggregate gain hides a complete loss of baseline matches.
- Unknown words disappear. For example, “sit down”, “kindly sit down”
  and “sit down twice” share the same features in this pilot despite the
  unsupported repetition modifier. Adjusting a threshold cannot separate
  identical vectors.
- As an exploratory sensitivity check after the frozen run, a 0.50 cutoff
  admitted all 12 “could I … now?” negatives in each representation.
  No alternative threshold was adopted. Zero observed false accepts on a
  handful of templates gives weak evidence about household reliability.

Keep the exact baseline and collect separately authorized, independently
labeled trials before reconsidering enforcement. Include bare commands
in future training and reserve fresh speakers, sessions and paraphrase
families for testing. Track exact-command regressions separately. This
pilot does not test Whisper, the owner’s matcher, noise or discovery.
