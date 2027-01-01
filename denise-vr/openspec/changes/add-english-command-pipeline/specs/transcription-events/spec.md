# Transcription events

## Purpose

Let a separate application consume final, ordered acoustic transcriptions without parsing terminal messages or accessing the microphone.

## ADDED Requirements

### Requirement: Select English explicitly

The acoustic listener SHALL support independent `--language auto|en` and `--output text|jsonl` selections for a single listening session. Defaults MUST remain automatic multilingual decoding and plain text. Only an explicit owner-initiated listen command with a trusted target may start this stream. The options MUST leave recording, replay, local transcription and benchmark defaults unchanged.

#### Scenario: English session
- **WHEN** the owner selects English and JSON Lines
- **THEN** Turbo decodes with English selected and reports the requested mode as `en`
- **AND** the listener makes no claim to have detected the speaker’s language

#### Scenario: Existing invocation
- **WHEN** neither option is supplied
- **THEN** the listener prints only nonempty final transcripts as plain text with automatic language selection

#### Scenario: Invalid selection
- **WHEN** a requested language or output mode is unsupported
- **THEN** the listener fails before any microphone connection

### Requirement: Emit complete, bounded events

In JSON Lines mode the listener SHALL flush one version 1 UTF-8 object per decoded phrase, including empty results, in capture order. It MUST include a session ID, increasing sequence, decoder mode, text, source interval, cap flag, model and detector identity, signal levels and decoding time. Each line including LF MUST fit within 16 KiB. Human diagnostics MUST stay on stderr.

#### Scenario: Preserve the decoded wake word
- **WHEN** the decoder returns “Denise, sit down.” or just “Sit down.”
- **THEN** the v1 `text` field carries exactly that result without removing or inserting the name
- **AND** the producer adds no wake authorization field

#### Scenario: Punctuation and embedded line breaks
- **WHEN** a finalized transcript contains quotes, Unicode or a newline
- **THEN** one parseable line carries the unchanged text with JSON escaping and no surrounding banner

#### Scenario: Empty or capped phrase
- **WHEN** the decoder returns empty text or the detector reaches the phrase cap
- **THEN** the event preserves the empty text or cap flag so downstream software can reject the phrase

#### Scenario: Oversize output
- **WHEN** an event would exceed the byte limit
- **THEN** the listener emits no truncated transcript and reports the loss without quoting its contents

### Requirement: Account for loss and shut down safely

The listener SHALL maintain bounded buffering, expose cumulative queue losses and arrival gaps over 100 ms in events and print final counts on stderr. It MUST keep audio and transcripts in memory only, release capture on cancellation, stream error or closed output, and never consume decisions from the interpreter or issue robot actions.

#### Scenario: Slow consumer
- **WHEN** the existing capture queue fills
- **THEN** the listener reports a dropped phrase and the next delivered event reflects the loss
- **AND** later phrases cannot be joined to the dropped phrase

#### Scenario: Consumer exits
- **WHEN** a write encounters a closed pipe
- **THEN** capture is stopped and the SSH capture process is released without an automatic reconnect or a saved recording
