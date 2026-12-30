# Acoustic speech detection

## Purpose

Keep mechanical noise out of Studio transcription while measuring whether the detector preserves real French and English speech from Denise’s microphone.

## ADDED Requirements

### Requirement: Select the detector explicitly

The acoustic check, listener, recorder and offline replay SHALL support RMS and Silero detection. New captures SHALL default to RMS with the existing threshold and buffer options. Selected detectors MUST be ready locally before capture starts. The application MUST reject incompatible settings, missing components or invalid model files without silently switching detectors or downloading anything.

#### Scenario: Existing usage
- **WHEN** an owner runs an existing RMS capture command without installing Silero
- **THEN** the command retains its current detector, settings and behavior

#### Scenario: Missing or invalid Silero installation
- **WHEN** the owner selects Silero without a working runtime and verified model
- **THEN** setup fails with local preparation instructions before opening SSH or starting a take

#### Scenario: Different threshold units
- **WHEN** the owner supplies an RMS amplitude threshold with Silero selected
- **THEN** the command rejects the combination and explains how to select the RMS detector

### Requirement: Apply consistent speech boundaries

Silero SHALL process incoming audio continuously and independently of the RMS gate. For identical audio, settings and runtime, live capture and replay SHALL yield the same ordered speech intervals in source sample coordinates. Only completed intervals SHALL trigger automatic transcription. Checks SHALL report detector activity without requiring Whisper. Detector state MUST reset between takes and after interruption.

#### Scenario: Sustained background noise without detected speech
- **WHEN** a noise-only take exceeds the RMS threshold but Silero never signals speech
- **THEN** Silero produces zero completed phrases, makes zero automatic Whisper calls and reports zero nonempty outputs

#### Scenario: Soft command followed by silence
- **WHEN** Silero confirms speech below the RMS threshold and observes the configured end pause
- **THEN** the listener submits one complete interval including available pre-roll to the existing multilingual decoder
- **AND** replay identifies the same interval even when input arrived in different batches

#### Scenario: Interrupted or unfinished speech
- **WHEN** the connection fails or a take ends with an open phrase
- **THEN** no incomplete phrase is submitted, a failed capture cannot be accepted and a normally ended take reports the unfinished interval
- **AND** the next take begins with empty detector state

### Requirement: Preserve recordings and detector provenance

The recorder SHALL retain only owner-accepted takes, preserving unmodified source PCM even when no speech is detected. Each session SHALL identify its capture detector, parameters and applicable model and runtime versions. Resumption MUST prevent mixing incompatible capture settings. Existing sessions without detector metadata SHALL retain their original RMS interpretation and timestamps.

#### Scenario: Legacy session
- **WHEN** the owner replays a session saved before detector selection was introduced
- **THEN** the default uses its recorded RMS threshold and the original audio, labels and annotations remain unchanged

#### Scenario: Change detector during recording
- **WHEN** the owner tries to resume an RMS session using Silero
- **THEN** the recorder refuses before capture and explains how to resume with matching settings or start a separate session

### Requirement: Compare detectors on the same evidence

Offline replay SHALL permit either detector on the same validated session without microphone, SSH or network access. Private reports SHALL distinguish capture and replay detector identities, retain the dataset fingerprint and separate measured receiver latency from offline timings. Each report SHALL preserve the marked-speech comparison, bilingual scores, detection failures and noise rates. Console summaries SHALL contain aggregates only.

#### Scenario: Speech lost during detection
- **WHEN** manually marked speech decodes correctly but the selected detector produces no overlapping phrase
- **THEN** the marked result remains a hit and the automatic result records a detector miss, empty transcription and missed command where applicable

#### Scenario: Reuse noise-only recordings
- **WHEN** the owner replays the same walking takes once with each detector
- **THEN** each result identifies the same source recordings and duration, reports trigger and nonempty transcript counts per minute and distinguishes capped and unfinished phrases
- **AND** no speech recognition accuracy is inferred from the absence of noise triggers

#### Scenario: Receiver timing belongs to the original run
- **WHEN** a Silero replay uses audio recorded with RMS
- **THEN** any live response measurement remains attributed to RMS and the report identifies Silero timing as offline only
