# Denise microphone evaluation

## Purpose

Evaluate the face microphone under ambient and walking noise while the Studio handles bilingual transcription and Denise remains under the owner’s control.

## ADDED Requirements

### Requirement: Explicit audio-only access

Only an owner-initiated remote check, listen or recording session with an explicit, trusted SSH destination SHALL open a connection. The application MUST NOT discover devices, substitute a different input, access the camera, change robot settings, interrupt existing services, control movement or execute speech. Existing Mac commands, offline replay and routine tests MUST remain independent of Denise.

#### Scenario: Unspecified or untrusted destination
- **WHEN** the operator omits the target or SSH cannot verify the host or authenticate
- **THEN** the command fails with a useful diagnostic and no capture begins on another input

#### Scenario: Microphone already in use
- **WHEN** the device refuses capture because another process holds it
- **THEN** the application reports the conflict and stops without changing that process or its configuration

### Requirement: Diagnose and stop capture reliably

A bounded check SHALL report received duration, format, signal level, clipping, silence and observed stream interruptions without storing audio. A stalled, truncated or failed input MUST stop capture, identify the failure and discard any partial utterance or pending take. Cancellation SHALL release the SSH session and its own capture process.

#### Scenario: Silent input
- **WHEN** the check receives only zero samples
- **THEN** it distinguishes a silent stream from a connection that delivered no samples and flags the input for investigation

#### Scenario: Connection lost mid-phrase
- **WHEN** the stream breaks while the owner is speaking
- **THEN** no partial phrase is submitted for recognition or saved and the application requires an explicit restart

### Requirement: Live bilingual transcription on the Studio

The remote listener SHALL use the prepared local FP16 Turbo model with automatic language detection by default. It SHALL preserve the existing phrase detector for the baseline, emit final transcripts in order, identify capture or queue losses and keep live audio and text in memory apart from terminal output.

#### Scenario: Mixed-language speech
- **WHEN** the owner speaks a Québec French command and then an English phrase separated by silence
- **THEN** the Studio emits each nonempty result once in the spoken language and sends neither text nor instructions back to Denise

#### Scenario: Model unavailable
- **WHEN** the required local checkpoint is missing or invalid
- **THEN** listening fails before connecting, with no download or fallback to another model

### Requirement: Owner-led acoustic sessions

A separate guided recorder SHALL disclose destination and retention, wait for the owner to start each take, and save only accepted unfiltered recordings and associated measurements outside Git. It SHALL support noise-only takes and the versioned 22 bilingual prompts, recording motion condition, background, speaker label and distance where applicable. Walking SHALL be a description supplied by the owner.

#### Scenario: Noise without speech
- **WHEN** the owner records stationary or walking noise without speaking
- **THEN** the take can be accepted regardless of the speech threshold and contributes measured noise duration without a speech reference

#### Scenario: Rejected or interrupted take
- **WHEN** the owner rejects a take or recording stops before acceptance
- **THEN** the pending take is discarded and earlier accepted takes remain available for resumption

### Requirement: Separate acoustic, detection and recognition errors

Offline replay SHALL validate the accepted data and compare owner-marked speech intervals with automatic detection on the same unfiltered takes using identical decoding settings. Reports SHALL distinguish noise-only triggers and nonempty transcripts per minute, missed or fragmented speech, normalized word error rate, exact and equivalent command hits, and sample counts by condition and language.

#### Scenario: Detector misses a recognizable command
- **WHEN** the marked interval decodes correctly but automatic detection emits no phrase
- **THEN** the marked result retains its hit and the automatic result counts a missed detection, a command miss and all reference words deleted

#### Scenario: Footsteps trigger the detector
- **WHEN** 60 seconds of walking alone trigger three phrases and one nonempty transcript
- **THEN** the report shows three triggers and one nonempty transcript per minute, with no command or word-error denominator for this sample

### Requirement: Report signal quality and timing privately

Reports SHALL include signal levels, noise spectrum, clipping, estimated signal-to-noise ratio when measurable, stream faults and separate live response and offline decode timings. Raw evidence SHALL remain private and only aggregates SHALL appear in benchmark output.

#### Scenario: Receiver timing only
- **WHEN** the Studio knows the arrival time of the final speech block and the transcript emission time but lacks synchronized source timestamps
- **THEN** it reports the elapsed time as receiver latency and marks total acoustic end-to-end latency unavailable

#### Scenario: Incomplete or invalid evidence
- **WHEN** reference boundaries, matching noise or live timing evidence are missing
- **THEN** the affected metrics are marked unavailable with reasons, and coverage is explicit
- **AND** corrupted audio or inconsistent metadata prevent publication of a complete comparison
