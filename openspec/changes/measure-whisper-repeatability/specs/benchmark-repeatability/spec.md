# Benchmark repeatability

## Purpose

Determine whether replaying identical speech changes transcripts, command scores or recognition time under the existing Whisper decoding policy.

## ADDED Requirements

### Requirement: Repeat a controlled comparison

A separate offline benchmark SHALL run small, large-v3-turbo and large-v3 in both automatic and fixed-language modes with the same five distinct seeds per configuration. It SHALL keep input order, audio, prompts, hints and decoding policy constant across seeds. Warm-ups SHALL be excluded from scoring.

#### Scenario: Replay one full recording set
- **WHEN** the owner starts a repeatability run on a valid 22-clip session
- **THEN** there are 30 model, mode and seed combinations with 22 scored outputs each
- **AND** the report distinguishes 660 observations from 22 unique recordings

#### Scenario: Existing single comparison
- **WHEN** the owner invokes the original single-run command
- **THEN** the existing six-run, 132-result behavior and report format remain available

### Requirement: Observe stochastic retries

For each scored clip the benchmark SHALL count actual decoding attempts at positive temperature and report how many clips needed at least one retry. It SHALL preserve empty and suppressed results. Missing retry observations MUST NOT be reported as zero.

#### Scenario: Two windows and two fallback calls
- **WHEN** one clip uses temperatures 0, 0.2 and 0.4 for a window and 0 for another
- **THEN** the clip contributes two retries and one retried observation even if no text survives

#### Scenario: Greedy decoding throughout
- **WHEN** every window is decoded only at zero temperature
- **THEN** the report shows zero retries and identifies that no sampling occurred

### Requirement: Separate transcript and command scores

The benchmark SHALL preserve normalized word error rate and exact command accuracy, and separately score command equivalence with a fixed, versioned full-phrase list. Equivalences SHALL only apply after decoding to command prompts of the matching language. Empty outputs count as misses. Conversation clips SHALL contribute to word error rate only among these three scores.

#### Scenario: Approved homophone
- **WHEN** the French reference is “Denise, dis oui” and the recognized words are “Denise dit oui”
- **THEN** the result counts one word edit, an exact miss and an equivalent hit

#### Scenario: Opposite or extended command
- **WHEN** the reference is “Denise, dis oui” and the recognized words are “Denise dit non” or “Denise dit oui demain”
- **THEN** both exact and equivalent matching fail

### Requirement: Quantify variability within each session

The report SHALL show per-seed values and the mean and sample standard deviation of each accuracy metric by model, mode and language. It SHALL report normalized transcript agreement per clip, retry frequencies, warm median and 95th-percentile latency, and distinguish command timings from all-clip timings.

#### Scenario: Stable mistake
- **WHEN** the same incorrect normalized text appears in all five replays
- **THEN** the clip is stable and all five exact scores remain misses

#### Scenario: Variable spelling
- **WHEN** two distinct normalized spellings across five runs map to the same approved command
- **THEN** the clip is unstable for transcription even if equivalent command accuracy is 100%

### Requirement: Preserve private evidence and session boundaries

Each successful experiment SHALL save a separate private report outside Git with dataset and checkpoint identities, host, software, settings, seeds and equivalence version. Only aggregate results SHALL be printed. Replay MUST NOT open the microphone, use networking, contact a robot, alter live defaults or overwrite prior results.

#### Scenario: Later recording session
- **WHEN** the same protocol is applied to another recording set
- **THEN** its report identifies the new dataset and computes variation only within that session

#### Scenario: Failed or incomplete run
- **WHEN** a worker fails or a required observation is missing or duplicated
- **THEN** the experiment fails with the affected configuration and clip where available and publishes no complete summary
