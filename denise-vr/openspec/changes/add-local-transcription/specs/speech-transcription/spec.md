# Speech transcription

## Purpose

Let the owner check what Denise hears in French and English on either Mac, without sending speech elsewhere or activating the robot.

## ADDED Requirements

### Requirement: Select the Mac microphone

The application SHALL listen continuously to the default Mac input or an input explicitly selected in TOML. It SHALL identify the active device and report when it is ready.

#### Scenario: Start with the system default
- **WHEN** the user starts listening with a prepared model and no configuration file
- **THEN** the application opens the default input and reports readiness once it can accept speech

#### Scenario: Use a different microphone
- **WHEN** the configuration selects an available external input
- **THEN** the application captures from that input and identifies it to the user

#### Scenario: Cannot use the requested device
- **WHEN** the configured input is missing, unsupported or denied by macOS
- **THEN** the application exits unsuccessfully with instructions for checking input selection and microphone access
- **AND** it does not silently open a different input

### Requirement: Transcribe in the spoken language

The application SHALL default to automatic language detection for each phrase and support fixed French and English modes via TOML. It SHALL transcribe speech in its original language, including Québec French, without requiring a wake word.

#### Scenario: Switch languages in one session
- **WHEN** the speaker says “Il fait frette à matin” followed after a pause by “It's cold this morning” in automatic mode
- **THEN** the first result is in French and the second is in English, in that order

#### Scenario: Short phrases in a fixed language
- **WHEN** the user selects `fr` for “Denise, dis oui” or `en` for “Denise, say yes”
- **THEN** each phrase is decoded using the selected language without translation or automatic language switching

#### Scenario: Reject invalid settings
- **WHEN** the settings file is unreadable, malformed or specifies a language outside `auto`, `fr` and `en`
- **THEN** startup fails with an actionable configuration error before opening the microphone

### Requirement: Print results during capture

The application SHALL emit each nonempty final result once on standard output, in capture order. Diagnostics SHALL go to standard error. The application SHALL continue capturing while recognition runs.

#### Scenario: Complete a short phrase
- **WHEN** the speaker pauses for 600 ms after a short phrase
- **THEN** the application submits the phrase for recognition and flushes its text as soon as decoding finishes without waiting for further speech or shutdown

#### Scenario: Continuous speech
- **WHEN** speech continues for more than 10 seconds without a qualifying pause
- **THEN** the application submits the first 10 seconds for recognition and continues processing the remaining speech without replaying that audio

#### Scenario: Quiet input
- **WHEN** the microphone supplies silence or the recognizer returns only whitespace
- **THEN** the application prints no transcript line

#### Scenario: Audio is lost
- **WHEN** the input overflows or pending speech exceeds the processing capacity
- **THEN** the application warns about lost audio, keeps the backlog bounded and resumes with fresh input without joining speech across a gap

### Requirement: Keep listening local and separate from robot control

The application SHALL perform inference offline from a prepared local model and keep audio and transcripts in memory apart from terminal output. It MUST NOT discover, contact or control a robot or interpret text as instructions.

#### Scenario: A command is spoken offline
- **WHEN** the model is present, network access is unavailable and the speaker says “Denise, danse”
- **THEN** the only result is a transcript, with no network attempt, robot tool invocation, action request or application-created recording or transcript file

#### Scenario: The model is missing
- **WHEN** the specified local model is unavailable
- **THEN** listening exits unsuccessfully before capture with instructions for preparing the model, without attempting a download or remote fallback

### Requirement: Release the microphone

The application SHALL stop capture and release the input on user interruption or fatal failure.

#### Scenario: Stop listening
- **WHEN** the user presses Ctrl-C during capture
- **THEN** the microphone closes promptly, pending audio is discarded and the session ends without a traceback

#### Scenario: Runtime failure
- **WHEN** the input stream fails or the recognizer raises a fatal error
- **THEN** the application closes the stream, reports the failure and exits unsuccessfully
