# Build a reusable motor noise library

## Why

The original minute of walking audio shows recurring noise bursts, but the pace was unrecorded. Grouping new recordings by typical walking pace lets us compare suppression methods on the same audio while keeping turns as part of normal walking.

## What Changes

- Use the existing owner-led recorder for two 15-second noise takes each of standing still, slow walking and fast walking. Include natural turns and the brief slowdowns that come with them.
- Add an offline noise profile command that groups accepted noise takes by explicit owner labels. Allow a usable time range if recording starts before walking begins or continues after it ends.
- Keep the original four walking takes as a separate reference with unknown pace. Preserve the transient in take 2.
- Save a private, versioned index of sources and measurements. Report duration, levels, frequency bands, repeating noise patterns and quality warnings by condition. Identify partial coverage.
- Keep room background separate from motion so future household tests can use the same recordings and analysis conventions.

## Capabilities

### New Capabilities

- `acoustic-noise-library` — Reuse validated, labeled noise recordings and compare their acoustic properties offline across sessions.

### Modified Capabilities

## Impact

The acoustic CLI gains one local analysis command, offline tests and a field guide. Reuse existing Python, NumPy, SciPy, session validation and private storage. Capture, replay, detector defaults and FP16 Turbo stay unchanged. No robot access during analysis, no extra audio copies and no suppression in this change. Household recording and evaluations with bilingual speech follow separately.
