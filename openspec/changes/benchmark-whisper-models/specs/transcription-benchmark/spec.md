# Transcription benchmark

## Purpose

Help the owner choose a local Whisper model by comparing recognition quality, speed and memory on the same Québec French and English recordings.

## ADDED Requirements

### Requirement: Guided recording requires explicit participation

The application SHALL offer a separate guided recording command. It SHALL disclose the destination and retention of recordings before opening the microphone, wait for the owner to start each take and save only explicitly accepted takes outside Git. Ordinary transcription MUST continue to save no audio or transcripts.

#### Scenario: Accept a take
- **WHEN** the owner starts a prompted take and accepts it after capture ends
- **THEN** the recorder saves a local audio clip linked to a stable ID, reference text, language and category
- **AND** it closes the microphone between takes and offers the next prompt

#### Scenario: Retry or interrupt
- **WHEN** the owner retries, declines or interrupts a take
- **THEN** the microphone closes, the unaccepted audio is discarded and earlier accepted clips remain intact
- **AND** the owner can resume at the first unfinished prompt

#### Scenario: Unusable take
- **WHEN** a take contains only silence, overflows or reaches the recording limit before the owner finishes
- **THEN** the recorder explains why the take cannot be used and offers a retry without saving it

### Requirement: Replay the same bilingual evaluation set

The benchmark SHALL validate the complete set of reference clips before scoring. It SHALL replay identical audio in the same order for multilingual small, large-v3-turbo and large-v3, once in automatic mode and once with the known language per clip. It MUST NOT give a decoder the reference text or expected command.

#### Scenario: Run a complete comparison
- **WHEN** all models and a complete set of N prompts are available
- **THEN** the report contains six scored results per prompt, excluding warm-ups
- **AND** each model receives no language hint in automatic mode and the matching French or English hint in fixed mode

#### Scenario: Missing prerequisites
- **WHEN** a recording is missing or invalid, an ID is duplicated, or a required local model is missing
- **THEN** the benchmark names the problem and exits unsuccessfully without downloading files or presenting a partial comparison as complete

#### Scenario: An inference fails
- **WHEN** a decoder raises an error during a run
- **THEN** the benchmark identifies the failing model, mode and clip, exits unsuccessfully and preserves previously completed reports

### Requirement: Score the words and commands separately

The report SHALL include reference and recognized text per clip, normalized word error rate across all phrases and normalized exact-match counts for command phrases. It SHALL separate results by model, mode and language, show denominators and count empty transcriptions as errors.

#### Scenario: Typography versus recognition errors
- **WHEN** “Denise, dis-oui !” is compared with “denise dis oui” and “Denise, à si” with “Denise, assis”
- **THEN** only the first pair matches, and the second contributes two word edits

#### Scenario: Missing words
- **WHEN** a decoder returns empty text for “Denise, danse”
- **THEN** the report counts two deletions and one missed command and retains that clip in all relevant totals

### Requirement: Measure comparable resource use

The benchmark SHALL report model preparation time, first decode time, warm per-clip decode latency, median and slowest warm latency, and peak MLX allocation for each model and mode. The report SHALL distinguish offline processing time from live response time.

#### Scenario: Cold start and warm measurements
- **WHEN** a model and mode finish processing the set
- **THEN** the warm summary excludes loading, warm-up, microphone pauses and file I/O
- **AND** the peak includes model loading and inference and excludes allocations from earlier candidates

### Requirement: Keep evaluation local and reproducible

The benchmark SHALL print a summary and save a new local machine-readable report outside Git with the host, software versions, model identities, decoding settings and dataset identity. Replay MUST work offline without microphone access. Recording and replay MUST NOT contact a robot, execute spoken instructions, upload data or change live defaults.

#### Scenario: Repeat an offline run
- **WHEN** the owner reruns a saved dataset with microphone access and networking disabled
- **THEN** the benchmark creates a separate report for the same inputs and leaves recordings, prior reports and live settings unchanged
- **AND** a clip saying “Denise, danse” is scored only as text
