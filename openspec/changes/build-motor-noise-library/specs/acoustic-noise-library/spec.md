# Acoustic noise library

## Purpose

Keep a reusable collection of unmodified noise recordings from Denise so the owner can compare motion conditions and test future noise suppression against identical audio.

## ADDED Requirements

### Requirement: Select validated recordings offline

Analysis SHALL use only accepted noise takes from explicitly named private acoustic sessions. It MUST work without microphones, robot access, network access, detector weights or transcription models. It MUST leave source files unchanged.

#### Scenario: Previous recording with speech prompts
- **WHEN** a supported session contains both noise takes and prompted speech
- **THEN** only accepted noise takes contribute to the library and no speech is transcribed

#### Scenario: Invalid evidence
- **WHEN** a requested session fails integrity or privacy checks or contains no accepted noise
- **THEN** analysis explains the issue and publishes no new comparison

### Requirement: Distinguish observed conditions

The library SHALL keep owner-supplied motion labels separate from recorded background and distinguish stationary, slow walking, fast walking and walking at unknown pace. Natural turns and brief slowdowns SHALL stay in the owner’s walking group. The library MUST reject conflicting motion labels and duplicate selections. It MUST NOT infer pace from rhythm or session names.

#### Scenario: Existing walking minute
- **WHEN** the owner includes four unlabeled walking takes as walking at unknown pace
- **THEN** the report counts 60 seconds separately and gives no credit toward any labeled motion target

#### Scenario: Background changes
- **WHEN** two stationary sessions have different background labels
- **THEN** their measurements and coverage remain separate

#### Scenario: Incompatible selection
- **WHEN** an owner selects a stationary recording as fast walking or assigns one session to two groups
- **THEN** analysis refuses the selection before publishing

### Requirement: Keep explicit usable intervals

The owner SHALL be able to select one continuous usable interval per noise take. Whole takes SHALL be the default. Analysis MUST preserve complete original durations and distinguish them from analyzed durations.

#### Scenario: Short walking interval
- **WHEN** a 15-second take includes walking from second 2 through the start of second 9 with a turn midway
- **THEN** only those seven seconds contribute to the profile and the full 15 seconds remain available

#### Scenario: Invalid interval
- **WHEN** an interval is empty, out of bounds, duplicated or refers to an unselected take
- **THEN** analysis rejects it without silently adjusting the selection

### Requirement: Compare noise across conditions

Each group SHALL report take count, coverage, signal levels, clipping, delivery gaps, power by frequency band and the repetition rate of changes in sound level when measurable. The report MUST distinguish incomplete coverage and unavailable measurements without requiring a separate turning condition.

#### Scenario: Partial collection
- **WHEN** the pilot has one slow walking take and two fast walking takes, all including turns
- **THEN** the report shows partial slow coverage, counts both fast takes and flags the missing stationary baseline

#### Scenario: Digital silence or short material
- **WHEN** the selected interval contains only digital silence or lacks enough samples for a rhythm estimate
- **THEN** the report explains which measurements are unavailable and retains the observed duration

#### Scenario: Isolated transient
- **WHEN** a selected take contains a full-scale sample
- **THEN** analysis flags it and keeps the sample in the measurements without giving that second extra weight in the average band shares

### Requirement: Reproduce a private comparison

Each run SHALL save a private, versioned report outside Git referencing validated source takes, their checksums, labels, selected boundaries and analysis settings. Identical selections SHALL have a stable fingerprint independent of input order and machine paths. Console results MUST remain aggregate only.

#### Scenario: Repeat on the other Mac
- **WHEN** the same sessions and selections are analyzed in another order on the other Mac
- **THEN** the fingerprint remains identical and a fresh report preserves earlier results without copying audio

#### Scenario: Different selection
- **WHEN** an owner changes a label or a selected interval
- **THEN** the new fingerprint distinguishes the comparison from the previous one
