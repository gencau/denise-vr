# Python listener and sample events

## Scope

Automated apply covers only the checkboxes below, all in `denise-vr`.
It must work with no sibling checkout. The owner writes every part of
`denise-brain`, including project setup, CMake, source, configuration,
tests and documentation. Do not create or edit that project during apply.

The [owner's C++17 learning plan](design.md#cpp-learning-plan) is separate.
Its first exercise can start independently of this checklist.

## 1. Publish the event contract and synthetic examples

- [x] 1.1 Document the version 1 JSON Lines contract in denise-vr. Include valid synthetic English events, empty and capped phrases, automatic mode and example decisions for the owner to compare by hand. Check UTF-8, byte limits, LF framing, field types and identifiers in an offline Python test.
- [x] 1.2 Add small replay examples for all seven prompts and representative rejections, with malformed-stream cases kept separate from normal output. Publish fixture hashes and instructions for copying and checking them independently. Test hash mismatch detection using a temporary altered copy. Keep expected decisions as data and omit any Python intent matcher.

## 2. Extend the Python listener

- [x] 2.1 Add independent language and output flags to acoustic listen. Verify default bilingual text output, explicit English selection, invalid arguments before connection and unchanged model checks, detector, recording, replay and benchmark behavior in pytest.
- [x] 2.2 Emit bounded final events with identifiers, timing, signal levels, cap status, mode and counters. Check the version 1 examples with fake capture and decoding. Cover silence, escaped text, empty output, excessive text, dropped phrases, arrival gaps and session identification without any emitted phrase.
- [x] 2.3 Test bounded queue behavior, Ctrl-C, stream errors and broken-pipe cleanup with simulated SSH. Verify no saved audio, no transcript files, no raw text in diagnostics and no impact on the authenticated connection outside capture.

## 3. Verify the independent handoff

- [x] 3.1 Verify fixture-driven Python output with a standard JSON reader and a simulated early-closing pipe. Check record order, identifiers, loss counters, stderr separation and cleanup without SSH, hardware, model downloads or a C++ executable.
- [x] 3.2 Update ACOUSTICS.md and AGENTS.md with the listener flags, sample locations, offline verification and rollback to bilingual text. Run the full offline pytest suite and verify the handoff instructions from the VR checkout alone.

## Workflow follow-up

- Python completion means the listener and examples are ready. It makes no claim about the status of the owner's interpreter.
- When the owner is ready, perform the [shared integration check](design.md#shared-integration-check) together. The owner decides when to request hints or review and owns all changes to `denise-brain`. Verify the interpreter spec and the shared pipeline before archiving the combined change.
- A stationary household trial requires separate owner participation. Keep recordings and private logs outside Git. No robot installation or physical execution is included.
- Keep the v1 examples as the exact-match baseline. The owner checks candidate spans, ambiguous matches and the no-candidate path in the brain. Codex owns [classifier training and C++ scoring](../add-intent-validation/tasks.md) separately. Compare scores together on synthetic examples before considering integration. Neither classifier work nor model availability blocks the listener checklist.
