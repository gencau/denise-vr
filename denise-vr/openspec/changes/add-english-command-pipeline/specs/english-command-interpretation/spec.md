# English command interpretation

## Purpose

Turn English transcript events into deterministic, inspectable dry-run decisions on the Studio and ARM64 Linux.

## ADDED Requirements

### Requirement: Run independently and reject invalid input

The standalone interpreter SHALL run offline on macOS and ARM64 Linux without Python, audio hardware, Whisper or robot software. It SHALL process one bounded JSON line at a time and emit one decision per complete input line. Malformed, oversized, unsupported, duplicate or out-of-order records MUST never produce an intent. Rejections MUST identify a reason without echoing untrusted input.

#### Scenario: Replay from a file
- **WHEN** the same synthetic session is replayed in a fresh process on either target with the same configuration
- **THEN** intent IDs and rejection reasons match in order and the process exits cleanly at EOF

#### Scenario: Invalid followed by valid
- **WHEN** a malformed or oversized line precedes a valid event
- **THEN** the interpreter rejects the entire bad line and evaluates the next event independently

#### Scenario: Repeated event
- **WHEN** the same session and sequence are received twice
- **THEN** the second event is rejected without a second mock action

### Requirement: Separate candidates from accepted commands

After event and wake checks, the interpreter SHALL locate whole-token dictionary phrases in the complete normalized remainder. It MUST keep the longest nested alias of the same intent at a single occurrence, retain its span and surrounding text, and reject multiple or ambiguous candidates. A candidate alone MUST NOT produce a decision to act. Only an eligible utterance with zero candidates MAY be considered for offline vocabulary review.

#### Scenario: Context around a nested alias
- **WHEN** “Denise, could you sit down?” matches both “sit” and “sit down”
- **THEN** there is one `sit` candidate covering “sit down” with the question intact and the baseline rejects the non-exact command

#### Scenario: Multiple occurrences
- **WHEN** “Denise, sit down and stand up” or “Denise, sit, sit” contains two occurrences
- **THEN** the interpreter rejects the event without validation, discovery or a mock action

#### Scenario: No candidate
- **WHEN** “Denise, have a seat” contains no configured phrase
- **THEN** the decision is `unknown_command` and any later suggestion remains separate from the decision

#### Scenario: Validation cannot trigger discovery
- **WHEN** a candidate is rejected or its validation fails
- **THEN** no discovery request or substitute candidate is allowed for that event

### Requirement: Match complete English commands

The standalone baseline SHALL accept only complete, uncapped, nonempty English-mode events. It MUST require the standalone wake word Denise first and an exact configured phrase in the same event after normalization. The initial dictionary SHALL cover sit, stand, yes, no, follow, dance and come. Only one intent is allowed. Dictionary errors and collisions MUST fail startup before input is consumed.

#### Scenario: Recognized phrase
- **WHEN** an English event contains “DENISE, sit down!”
- **THEN** the result carries the input identifiers and the single intent `sit`

#### Scenario: Household conversation
- **WHEN** an event contains “sit down”, “Denisette, sit down”, or “I told Denise to sit down”
- **THEN** the result reports a missing leading wake word and carries no intent

#### Scenario: Acoustic trigger with a missing name
- **WHEN** an upstream detector heard “Denise” but the otherwise eligible English event contains only “Sit down.”
- **THEN** the interpreter rejects it with `missing_wake` and no intent, even if an extra field claims a wake detection

#### Scenario: Dangerous partial match
- **WHEN** the owner says “Denise, don't stand up”, “Denise, dance and sit down” or “Denise, do you love me?”
- **THEN** the baseline rejects the command even if a candidate was located and invokes no fallback action

#### Scenario: No carryover
- **WHEN** “Denise” and “dance” arrive as separate events
- **THEN** the first lacks a command and the second lacks a wake word

#### Scenario: Ineligible speech
- **WHEN** a phrase is capped, empty, or marked as automatic language mode
- **THEN** the interpreter returns the corresponding rejection even if some text matches a command

#### Scenario: Conflicting aliases
- **WHEN** two configured phrases normalize to the same wording
- **THEN** startup fails with a configuration error identifying the conflict

### Requirement: Remain dry-run only

Every decision SHALL explicitly indicate dry-run mode. Only a validated intent MAY reach an in-memory mock. The interpreter MUST have no physical executor, command shell, network listener, device discovery, firmware access or path for speech or configuration to enable movement.

#### Scenario: Accepted movement phrase
- **WHEN** a valid command requests a dance
- **THEN** the mock records a proposed dance only and the process sends nothing to Denise

### Requirement: Support private household diagnostics

The interpreter SHALL default to no persistent logging. Opt-in local logs MUST be size-bounded, owner-only and outside Git. They SHALL identify decisions and rejection reasons, session timing, audio diagnostics and configuration version without retaining audio or transcript text by default. Transcript retention MUST require separate explicit opt-in. Owner annotations MUST remain distinguishable from observations and cannot issue intents.

#### Scenario: Review a misclassification
- **WHEN** the owner marks a logged decision as incorrect
- **THEN** a separate annotation references the original event and expected intent without changing the original decision or active dictionary

#### Scenario: Detector missed the speaker
- **WHEN** no transcript event exists for an attempted command
- **THEN** the owner can record a session-relative miss with an expected intent without inventing a transcript

#### Scenario: Routine household session
- **WHEN** diagnostics are enabled without transcript retention and rotation occurs
- **THEN** all retained files respect the configured size and count limits and contain neither transcript text nor raw audio
