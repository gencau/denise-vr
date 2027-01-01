# RNNoise benchmark

## Purpose

Measure how pretrained RNNoise affects bilingual recognition of speech mixed with Denise’s recorded noise, independently of sample-rate conversion.

## ADDED Requirements

### Requirement: Run an independent offline experiment

The RNNoise benchmark SHALL use validated local speech and noise sessions, a verified pretrained RNNoise build and local FP16 Turbo. It MUST preserve the adaptive benchmark, original recordings and live defaults. It MUST operate without Silero, network access, a microphone or a robot connection.

#### Scenario: Missing local dependency
- **WHEN** RNNoise is missing or incompatible
- **THEN** the RNNoise run explains how to prepare it without downloading anything, substituting a different filter or producing a success report
- **AND** existing unrelated commands remain available

#### Scenario: Repeat the previous selection
- **WHEN** the same speech and noise sessions are selected as in the adaptive benchmark
- **THEN** the original mixtures have the same selection fingerprint, source offsets, levels and checksums
- **AND** the comparison retains stationary, slow and fast conditions separately with turns included in walking

### Requirement: Isolate the effect of suppression

Each mixture SHALL yield a raw reference, a conversion-only reference and an RNNoise result with identical 16 kHz time windows. Only the latter two SHALL pass through the same 48 kHz conversion path. RNNoise MUST receive only the mixture, start fresh per example and preserve the full interval after delay compensation.

#### Scenario: Non-integral frame count
- **WHEN** the last portion of a mixture fills part of an RNNoise frame
- **THEN** the output includes the final interval, excludes padding and matches the raw reference in length and alignment

#### Scenario: Quiet speech or an empty result
- **WHEN** speech appears quiet or a detector would reject it
- **THEN** all three windows reach Turbo without gating or gain adjustment and empty transcripts count in the results

#### Scenario: Invalid audio
- **WHEN** an input or processed decoder window is clipped, nonfinite or has an incorrect length
- **THEN** the benchmark identifies the failed case and withholds the complete report

### Requirement: Show recognition changes against both references

The benchmark SHALL match model, automatic language selection, decoding options and seeds 42–46 across the three windows. It SHALL report exact and equivalent command outcomes, word error rate, empty results, retries and timing separately by language and condition, with per-session breakdowns. It MUST distinguish unique clips from repeated trials.

#### Scenario: A conversion changes a command
- **WHEN** raw speech is recognized correctly but both converted versions miss the command
- **THEN** the report counts a loss against raw and no additional loss against conversion alone

#### Scenario: Stationary loss despite walking improvement
- **WHEN** a previously correct stationary command is lost in either language and walking improves overall
- **THEN** the report flags the stationary loss independently of the walking score
- **AND** no result changes live behavior

### Requirement: Preserve private diagnostic evidence

The benchmark SHALL publish a fresh owner-only synthetic report outside Git only after validating complete results. It SHALL retain source and processing identities, settings, timings, trial text and scores for diagnosis. Generated audio MUST remain in memory. Console results MUST contain aggregates and run identifiers only.

#### Scenario: Investigate a missed command
- **WHEN** the owner inspects a completed report
- **THEN** they can identify the session, prompt, source interval, condition, seed, processing path and decoder outcome for each loss

#### Scenario: Incomplete comparison
- **WHEN** a run is interrupted or a required example, seed or processing path is missing or duplicated
- **THEN** no complete result is published and prior reports remain intact
