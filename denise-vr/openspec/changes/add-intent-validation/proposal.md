# Validate a proposed English command

## Why

“Please sit down” and “don't sit down” both contain a valid dictionary phrase.
We want to measure whether a small classifier can distinguish requests addressed
to Denise from mentions of the same action while keeping the final decision
in the owner's C++17 interpreter.

## What Changes

- Codex trains and evaluates a binary TF-IDF and logistic regression model in
  Python. Compare the full utterance after the wake word with a representation
  that replaces just the matched phrase with a command marker.
- Codex supplies a separate C++17 scoring library callable in-process. Check
  its results against the Python reference before any integration.
- Evaluate scores offline alongside the [exact-match baseline](../add-english-command-pipeline/design.md#candidate-extraction-and-the-final-decision).
  Keep current decisions unchanged. Measure false acceptances, missed requests,
  latency and memory before considering an acceptance threshold.
- Reserve eligible utterances with zero dictionary hits for a later, separate
  discovery experiment. Suggestions require owner review before any alias edit.

## Capabilities

### New Capabilities

- `intent-validation` — Score whether the speaker requests one proposed action, verify portable inference and evaluate errors without issuing commands.

### Modified Capabilities

## Impact

Plan a self-contained `denise-nlu/` component under this OpenSpec project.
Keep its training dependencies and native build independent of the voice
listener. The owner retains all changes to `denise-brain`, including integration,
routing, dictionary and decision policy. No change to v1 events or expected
decisions. No discovery model, live enforcement, microphone access, robot
connection, installation or physical execution in this change.
