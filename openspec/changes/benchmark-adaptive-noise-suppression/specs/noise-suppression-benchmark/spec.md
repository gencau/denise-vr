# Noise suppression benchmark

## Purpose

Measure the effect of adaptive noise suppression on recognition of French and English speech mixed with recordings from Denise, while protecting the original audio and the live application.

## ADDED Requirements

### Requirement: Run from validated private inputs

The benchmark SHALL use only explicitly selected, validated local speech and noise sessions and verified local models. It MUST operate offline without a microphone, SSH connection, robot control or changes to the live pipeline. Original audio and metadata MUST remain unchanged.

#### Scenario: Incomplete or incompatible evidence
- **WHEN** a required model, prompt, selected noise take or compatible recording is missing, invalid or corrupt
- **THEN** the benchmark reports the issue without downloading data, substituting sources or publishing a complete result

#### Scenario: Separate background conditions
- **WHEN** the three pilot sessions are selected
- **THEN** stationary, slow and fast walking are scored separately with turns retained in their walking group
- **AND** the original unknown-pace reference is excluded from those groups

### Requirement: Reproduce each noisy utterance

Each selected speech clip SHALL be paired with every selected condition under a versioned, deterministic mixing protocol. Both arms MUST start from the same mixture and use the same window, sample rate and duration. The report SHALL identify the sources, offsets, gains, achieved signal-to-noise ratios and selection fingerprint.

#### Scenario: Repeat a comparison
- **WHEN** the same sources and protocol are supplied in a different order
- **THEN** each utterance receives the same noise samples and gain, and both arms retain identical boundaries

#### Scenario: Invalid mixture
- **WHEN** a noise interval is too short or a mix would clip or contain nonfinite values
- **THEN** the benchmark identifies the failure and cannot publish that run as complete

### Requirement: Estimate noise from the mixture

The candidate SHALL use one bounded attenuation policy across conditions. It SHALL update its noise estimate only on frames classified as likely noise by local Silero on the original mixture. It MUST freeze updates on likely speech and uncertain frames, reset between examples and use no isolated source, transcript or reference speech boundary for adaptation.

#### Scenario: Speech interrupts background
- **WHEN** speech follows a period of noise and later subsides
- **THEN** the estimate stays fixed through the protected interval and can adapt again during subsequent confident noise
- **AND** the benchmark still decodes both arms even if Silero fails to identify the speech

#### Scenario: No reliable estimate
- **WHEN** no frame is eligible to initialize the noise estimate
- **THEN** the candidate preserves the input and records that suppression was inactive

### Requirement: Compare paired recognition results

The benchmark SHALL use multilingual FP16 Turbo with identical automatic language detection, decoding settings and matched seeds for each pair. It SHALL report results by speech session, language and noise condition, including strict and equivalent command gains and losses, word error rate, empty results, trial variability and separate offline processing and decoding costs.

#### Scenario: A command is lost
- **WHEN** the control recognizes a command and the filtered arm returns no text
- **THEN** the command counts as a loss and its reference words count as deletions
- **AND** improvements on other prompts cannot hide that loss

#### Scenario: A stationary regression
- **WHEN** walking improves and stationary recognition declines
- **THEN** the result flags the stationary regression and keeps it visible in the recommendation

#### Scenario: Incomplete trial matrix
- **WHEN** a required arm, seed, prompt or condition is missing or duplicated
- **THEN** the result cannot be published as a complete comparison

### Requirement: Keep synthetic evidence private and distinct

The benchmark SHALL publish fresh owner-only reports outside Git and print aggregate results only. It MUST keep mixtures and filtered audio in memory, distinguish repeated trials from unique clips and label findings as synthetic. No result SHALL automatically enable suppression.

#### Scenario: Completed experiment
- **WHEN** all pairs have been evaluated
- **THEN** the report preserves reproducibility details and prior results without saving generated audio
- **AND** the conclusion identifies what still needs verification through Denise's microphone before deployment
