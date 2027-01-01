# Design

## Context

The [v1 handoff](../../../examples/transcription-v1/README.md) already
separates transcription from decisions. The owner's current C++ matcher
returns the first matching dictionary entry. With “sit” before “sit down”,
that can discard useful context about the matched phrase. Removing the
question mark also hides a useful cue. The [brain plan](../add-english-command-pipeline/design.md#candidate-extraction-and-the-final-decision)
defines the changes the owner will make. Synthetic inputs let classifier work
proceed independently.

## Goals / Non-Goals

Test whether a binary model helps distinguish a request for the proposed
action from negations, mentions and other speech. Make that same scorer
callable directly from C++17. Preserve the interpreter's standalone mode.
Defer deployment, live policy changes, French, automatic alias updates and
multi-action reasoning. A model score grants no permission to move.

## Decisions

### Ownership and runtime

Codex maintains the standalone `denise-nlu/` component under `denise-vr/`
with its own Python 3.12 environment, native CMake target, tests and model
format. The owner maintains the sibling `denise-brain` library and decides
when to link the scorer. Avoid a circular dependency by testing the public
scoring interface with a tiny independent C++ consumer.

Use Python and scikit-learn on the Macs to fit, inspect and compare models.
Train once and export data for a C++17 library that loads once and scores
each request in memory. This avoids a resident Python process, request
framing and cross-process failure handling. The cost is reproducing the
feature calculation precisely. Verify it before measuring native performance.
Keep Python as the reference if native results diverge.

### Scoring contract

The brain validates v1, checks the leading name and resolves dictionary
matches first. Pass typed values directly. A portable fixture represents
the same values for offline comparison.

| Field | Meaning |
| --- | --- |
| `text` | Complete normalized English text after the name, at most 4,096 UTF-8 bytes. Preserve negation, question marks and surrounding clauses. |
| `candidate` | Stable nonempty configured intent ID, e.g. `sit`. |
| `phrase` | Exact normalized dictionary phrase at the selected occurrence. |
| `start_byte`, `end_byte` | Zero-based half-open UTF-8 byte range within `text`, aligned to complete tokens. These are independent of v1 audio sample offsets. |

Example synthetic fixture for a single call:

```json
{"text":"don't sit down","candidate":"sit","phrase":"sit down","start_byte":6,"end_byte":14}
```

Return the model version and a finite positive-class score, or a typed
failure with no score. The score estimates support for this request and
has no assumed calibration. The owner supplies the final policy. Reject
empty, overlong or malformed inputs, inconsistent spans and invalid model
state. A scorer can check the span while the brain remains responsible for
the alias-to-ID mapping. No persistent per-utterance state or logging.

### Training examples and interpretation

Label one example positive only when it asks Denise to perform exactly the
candidate action. Include direct commands and polite requests. Label
negations, reported speech, questions about the speaker, unsupported
modifiers and unrelated mentions negative. Keep ambiguous cases for review.
The existing v1 decisions measure exact matching. They cannot supply all
semantic labels. For example, “could you sit down?” is a positive request
even though it fails the exact baseline.

Compare full text, masked context and both together. Replace exactly the
selected span with one reserved feature token so “don't sit down” becomes
“don't <COMMAND>”. Keep the marker distinct from literal input. Keep the
intent ID for grouping and auditing. Avoid learning intent-specific priors
in the initial generalization experiment.

Define a shared tokenizer over normalized text. Retain contractions, question
marks and short words including “I”. Use separate feature names for each
representation, word unigrams and adjacent bigrams within each. Fit counts,
smoothed IDF and L2 normalization on training data only. Train binary logistic
regression and inspect signed feature contributions. Record seed, versions,
label mapping, split IDs and training settings.

### Evaluation before integration

1. Group related variants by source or template before splitting. Hold out
   independent sessions and speakers when available. Run a separate
   leave-one-intent-out evaluation that excludes all aliases of the held-out
   command from fitting and threshold selection.
2. Compare baseline decisions and a simulated policy on the same labeled
   attempts. Route ineligible, ambiguous and multiple matches to rejection.
   For a single candidate, apply deterministic vetoes for explicit negation
   and unsupported compound requests. Evaluate negations separately as model
   challenges even when vetoed. A valid score at or above the trial threshold
   is required for simulated acceptance. Errors and abstentions reject.
3. Choose trial thresholds on validation data, prioritizing fewer false
   accepts. Freeze each before testing. Report confusion counts, false
   accepts per negative, misses per request and model coverage. Include
   zero-hit requests in end-to-end misses. Separate detector errors from
   scoring errors, synthetic evidence from household evidence and results
   by intent. Mark missing denominators unavailable.
4. No score changes the current decision. Report disagreements and require
   owner review of false accepts and independent real-world evidence before
   proposing any enforcement policy. No fixed live threshold is assumed.

### Portable model and parity

Export a bounded, versioned data file with tokenizer rules identifier,
feature order, IDF values, coefficients, intercept, positive label and model
version. Use finite double precision values and round-trip-safe serialization.
Validate lengths, indexes, uniqueness, numeric ranges and compatible versions
before accepting a model. Ignore unknown features and abstain if none remain.

Compare feature indices and normalized weights, linear score and final
sigmoid output against Python. Start with an absolute tolerance of 1e-8 for
numeric comparisons. Require identical threshold decisions even within that
tolerance. Include invalid spans, punctuation, unknown words and threshold
boundaries. Measure model size, load time, peak memory and median/p95 scoring
time on the Mac. Record build target and whether any ARM64 Linux test is
native or emulated. Mac measurements do not establish board feasibility.

### Discovery and reviewed vocabulary

Only eligible utterances with zero hits may enter a later offline experiment.
A separate discovery model could suggest a known intent or abstain. It may
lack a reliable span, so never fabricate one or feed a suggestion directly
to this validator. Review “have a seat” as a potential alias for `sit`.
The owner edits TOML, checks collisions and replays positive and negative
examples before adopting an alias. Failed validation never invokes discovery.

## Risks / Trade-offs

- Boilerplate can leak across splits. Group related examples and publish
  counts of independent groups.
- Negation or a polite question may fool a linear model. Inspect errors by
  construction and report uncertainty before broadening acceptance.
- Feature vocabularies may retain household text. Use synthetic fixtures in
  Git. Require separate permission to reuse private examples and keep data,
  learned artifacts and detailed diagnostics private. Share aggregates only.

## Migration Plan

Run offline with prepared dependencies. Compare the scorer to reference
fixtures before the owner integrates it in observation mode. Leave the
baseline independently runnable. Removing the optional scorer restores
baseline-only operation. Any on-device trial requires a separate review of
the installed runtime, resources and supported lifecycle.
