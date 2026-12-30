# Tasks

## 1. Private evaluation set

- [x] 1.1 Define a versioned list of 22 prompts and the local manifest format. Test unique IDs, seven commands and four conversational prompts per language, Québec vocabulary and nonempty references.
- [x] 1.2 Implement private session storage outside Git. Test path containment, owner-only permissions, preservation of accepted takes, interrupted writes and resume from the first unfinished prompt. Document storage and deletion.
- [x] 1.3 Add `denise-vr benchmark record SESSION` and document the recording flow. Use fake input to verify notice before access, explicit start, manual stop, release before review, accept, retry, silence, overflow, timeout, permission denial and Ctrl-C. Verify that ordinary `transcribe` still writes no clips.

## 2. Offline model comparison

- [x] 2.1 Document separate preparation of all three MLX checkpoints. Validate model files, manifest, clip identity and WAV format before decoding. Test missing models, duplicates, incomplete sets and corrupt or changed clips with networking blocked.
- [x] 2.2 Implement `denise-vr benchmark run SESSION` with common 16 kHz input and isolated sequential workers. Use fake decoders to verify identical sample arrays and order, six combinations, correct language hints, consistent decoding options and no reference leakage.
- [x] 2.3 Measure preparation, first decode, warm timings and peak MLX allocation. Use a fake clock and memory counters to verify synchronization, warm-up exclusion, median, maximum and isolation between workers. Document units and measurement boundaries.

## 3. Scoring and reports

- [x] 3.1 Implement normalization, word edit distance and command exact matching. Test French accents, punctuation, apostrophes, “dis-oui”, “à si”, empty results, substitutions, insertions and unequal reference lengths. Check separate language totals by hand on a small fixture.
- [x] 3.2 Print a comparison table and save versioned private JSON. Test all 132 scored rows, raw and normalized comparisons, configuration and host metadata, repeat runs and failure reporting without overwriting previous results. Document how to interpret errors and timings.
- [x] 3.3 Update AGENTS.md with the separate recording and replay boundaries. Verify both CLI help pages and run `uv run --offline pytest` with fixtures that fail on unexpected microphone, network or robot access.

## 4. End-to-end comparison

- [x] 4.1 With the owner participating, capture one complete bilingual set on the MacBook. Verify 22 confirmed local clips, a matching manifest, release of the input and no private files in Git.
- [x] 4.2 Run the three prepared models in both modes offline on the same set. Verify complete reports, inspect French errors and English regressions, and summarize accuracy, latency and peak allocation with a model recommendation. Keep raw clips and reports private, identify untested hardware and verify that the live default is unchanged.
