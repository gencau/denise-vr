# Turbo quantization benchmark

## Purpose

Measure the effect of quantizing Whisper large-v3 Turbo on bilingual recognition, response time and resource use on one Mac.

## ADDED Requirements

### Requirement: Prepare a traceable candidate

The owner SHALL be able to generate a separate 4-bit candidate offline from the pinned FP16 Turbo checkpoint. Preparation SHALL preserve the source and identify the source and output weights, configurations and quantization settings. The benchmark MUST reject a mismatched source, corrupted candidate or candidate that loads without the expected quantization.

#### Scenario: Prepare on a Mac with only Turbo installed
- **WHEN** the owner prepares a candidate using a valid local FP16 Turbo checkpoint
- **THEN** the candidate loads with verified 4-bit weights, and the source files and live settings remain unchanged

#### Scenario: Mislabeled model
- **WHEN** the candidate contains unquantized weights or fails verification
- **THEN** the comparison fails with an actionable error and publishes no result

### Requirement: Compare like for like

A dedicated offline comparison SHALL replay a validated session on one host with FP16 and 4-bit Turbo. Both SHALL use identical samples in prompt order, decoding options, automatic and known-language modes, and seeds 42 through 46. Each trial SHALL have an isolated model load and an unscored warm-up.

#### Scenario: Complete session
- **WHEN** a comparison completes for 22 recorded clips
- **THEN** the report distinguishes 22 recordings from 440 scored observations across 20 trials
- **AND** each candidate observation has one baseline observation for the same clip, mode and seed

#### Scenario: Incomplete evidence
- **WHEN** a worker fails or a required trial or observation is duplicated or missing
- **THEN** the comparison exits unsuccessfully, identifies the failure and publishes no complete report

### Requirement: Expose changes in recognition and performance

The report SHALL separate spoken languages and language modes for word error rate, exact and equivalent command scores and paired command gains and losses. It SHALL use the existing versioned equivalences, retain retry and stability evidence, and distinguish unique affected clips from repeated outcomes. For each variant and mode it SHALL show weight file bytes, peak MLX allocation, preparation and first-decode times, and median and p95 warm decode times for commands and for all clips.

#### Scenario: One gain masks one loss
- **WHEN** one previously matched English command is missed and another is gained in all five automatic trials
- **THEN** the automatic English results show one distinct command clip lost and one gained, with five paired occurrences each, even if aggregate accuracy is unchanged

#### Scenario: French homophone
- **WHEN** the baseline returns “Denise dis oui” and the candidate returns “Denise dit oui” for the matching French command
- **THEN** the candidate incurs an exact loss and a word substitution while retaining the equivalent hit

### Requirement: Keep the experiment private and independent

The comparison SHALL save a unique private report outside Git per successful session, including recording and model fingerprints, host and software versions, settings, trial order and per-clip evidence. Console results SHALL be aggregate only. Preparation and comparison MUST NOT access the network, microphone or robot, change live selection or overwrite previous reports.

#### Scenario: Replay the same session twice
- **WHEN** the owner completes a second comparison for the same session
- **THEN** both reports remain available privately and no transcripts appear in console results

#### Scenario: Existing workflows
- **WHEN** the owner uses live transcription or either existing benchmark without preparing a candidate
- **THEN** the existing model selection, run counts and report formats remain available unchanged
