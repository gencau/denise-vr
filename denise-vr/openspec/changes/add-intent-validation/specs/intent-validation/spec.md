# English intent validation

## Purpose

Assess whether a speaker is asking Denise to perform one specific action proposed by the English dictionary matcher.

## ADDED Requirements

### Requirement: Evaluate one candidate in context

The validator SHALL accept one candidate ID, matched phrase, its start and end byte offsets, and the entire normalized post-wake utterance. It MUST preserve context and score only that candidate. Invalid inputs MUST return an explicit error without a score. Successful results MUST identify the model and provide a finite score in [0, 1] for the positive class. The validator MUST NOT choose another intent or issue a decision.

#### Scenario: Polite request and unrelated question
- **WHEN** “could you sit down?” and “should I sit down?” each contain the candidate `sit`
- **THEN** the evaluation preserves both questions and scores each against its own label, positive for the request and negative for the speaker's question

#### Scenario: Negation around a phrase
- **WHEN** the example is “don't sit down” with the phrase “sit down”
- **THEN** the masked representation retains “don't” and the label is negative even though the phrase is valid

#### Scenario: Invalid candidate span
- **WHEN** an offset falls inside a UTF-8 character, crosses a token boundary incorrectly, exceeds the text length or selects a different phrase
- **THEN** scoring fails without a partial prediction or transcript in diagnostics

### Requirement: Keep validation separate from discovery and decisions

Offline comparison SHALL preserve the exact-match baseline and record model predictions separately. Ineligible events, ambiguous matches and multiple occurrences MUST bypass scoring and discovery. Only otherwise eligible zero-hit cases MAY enter a separate offline review set. A rejected or failed validation MUST NOT be retried through discovery. The evaluation MUST NOT edit aliases, send decisions to the mock or execute actions.

#### Scenario: Rejected or unavailable score
- **WHEN** a candidate falls below the proposed threshold or its score is unavailable
- **THEN** the simulated validation policy rejects that candidate, preserves the independent baseline and makes no discovery attempt

#### Scenario: Novel wording
- **WHEN** an eligible “Denise, have a seat” has no configured alias
- **THEN** the validator is skipped, the baseline remains `unknown_command` and any later alias suggestion requires explicit owner review

#### Scenario: Conflicting commands
- **WHEN** two distinct command occurrences survive alias resolution
- **THEN** neither model receives the event and no intent is substituted

### Requirement: Provide portable native scoring

The classifier SHALL provide an independently buildable C++17 library that scores locally without Python, audio, network access or the interpreter. It MUST reject incompatible, malformed or nonfinite model data. Native and reference scores on shared fixtures MUST agree within a declared numerical tolerance and yield identical evaluation decisions before integration.

#### Scenario: Native replay
- **WHEN** the same exported model and synthetic examples run through both implementations
- **THEN** feature identities, scores within tolerance and threshold outcomes agree, including an unseen token and an apostrophe

#### Scenario: Incompatible export
- **WHEN** the feature schema is unsupported or coefficient dimensions differ from the vocabulary
- **THEN** model loading fails and subsequent requests cannot produce a successful score

### Requirement: Report evidence and protect private examples

The evaluation SHALL separate training, threshold selection and held-out testing by related examples. It MUST compare the exact baseline and proposed policy on identical labeled events, report false accepts and missed requests with denominators, and distinguish synthetic from household evidence. Private text, individual scores and models trained on private data MUST stay outside Git. Reuse of private text for training MUST require owner opt-in.

#### Scenario: Generalization to an unseen command
- **WHEN** a command family is reserved for testing
- **THEN** its aliases and variations stay out of fitting and threshold selection and the report identifies its results separately

#### Scenario: Limited evidence
- **WHEN** only synthetic examples or too few independent negatives are available
- **THEN** the report identifies the missing evidence and makes no recommendation to enable live validation
