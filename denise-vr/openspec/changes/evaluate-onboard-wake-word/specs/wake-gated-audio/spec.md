# Wake-gated audio

## Purpose

Evaluate how much audio Denise could keep local while preserving complete English commands for recognition on the Studio.

## ADDED Requirements

### Requirement: Keep the evaluation offline

The evaluation SHALL replay synthetic samples or explicitly selected local recordings into an in-memory receiver. It MUST leave live listening unchanged, open no microphone or network connection, and write no audio or transcript text. It MUST never contact the robot or execute commands.

#### Scenario: Idle replay
- **WHEN** silence, motor noise or unrelated speech plays without a wake trigger
- **THEN** the receiver gets zero audio bytes even if speech activity is detected
- **AND** the continuous comparison counts every input sample

### Requirement: Preserve audio across a wake detection

On a “Denise” trigger the simulated sender SHALL forward the last two seconds of available idle audio through the triggering block, then contiguous new samples in order exactly once. It MUST exclude samples from earlier utterances or sessions and MUST NOT invent missing samples.

#### Scenario: Trigger after the buffer wraps
- **WHEN** a trigger arrives three seconds into a fresh stream with the name near the end of the third second
- **THEN** the first audio covers seconds one through three, including the name
- **AND** the next sample follows the triggering block without a gap or duplication

#### Scenario: Early trigger
- **WHEN** only 400 ms of audio has arrived since reset
- **THEN** only those 400 ms precede the new audio, with no padding or stale samples

### Requirement: Bound each transmission

The sender SHALL close the utterance on local end of speech or at ten seconds total including buffered audio, whichever comes first. Further triggers while open MUST NOT extend or duplicate it. A cap MUST be reported as ineligible. On interruption or receiver failure the evaluation MUST discard incomplete output and never retry it or switch to continuous forwarding.

#### Scenario: Brief pause after the name
- **WHEN** the speaker pauses for 300 ms between “Denise” and “sit down” and then finishes with sustained silence
- **THEN** one utterance contains both parts and subsequent idle audio stays local

#### Scenario: Persistent noise or repeated triggers
- **WHEN** the endpoint never arrives and more triggers occur during the open interval
- **THEN** a single capped interval closes by ten seconds and forwarding stops until a fresh trigger

#### Scenario: Receiver fails mid-command
- **WHEN** the simulated receiver stops accepting samples
- **THEN** no partial phrase is submitted for transcription and the failure and bytes already forwarded are counted

### Requirement: Compare recognition and traffic on identical inputs

The evaluation SHALL compare continuous and triggered paths on the same timeline. It MUST preserve actual English FP16 Turbo results in memory, count omitted or clipped names separately from missed triggers, and record payload bytes, false triggers, misses, latency and resource measurements with their denominators or limitations. Scripted results MUST remain separate from detector accuracy.

#### Scenario: Missing name after a trigger
- **WHEN** the continuous path transcribes “Denise, sit down.” and the triggered path yields “Sit down.”
- **THEN** the comparison reports a lost complete phrase without inserting the name or overriding the interpreter's wake check

#### Scenario: False activation
- **WHEN** a detector opens on a known negative interval
- **THEN** the report counts a false trigger and all forwarded audio including pre-roll even if Turbo returns empty text

#### Scenario: Incomplete evidence
- **WHEN** no suitable detector, labeled negative duration or target measurements are available
- **THEN** the affected results are marked unavailable and the report makes no claim of onboard readiness
