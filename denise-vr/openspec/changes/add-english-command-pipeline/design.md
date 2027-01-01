# Design

## Context

Today [acoustic listen](../../../src/denise_vr/acoustic/commands.py) calls
[Turbo and the live receiver](../../../src/denise_vr/acoustic/live.py) in automatic
mode. A two-phrase queue separates capture and decoding. The receiver prints
nonempty transcripts and reports failures on stderr. The [RNNoise comparison](../benchmark-rnnoise/results.md)
supports keeping raw audio for this first stationary trial. Its synthetic
scores used automatic language selection and do not predict English-only
household accuracy.

## Goals / Non-Goals

Make the smallest useful end-to-end test possible with synthetic text and
no hardware. The Studio will also support a separately initiated household
trial. Keep the interpreter portable enough to test on Linux immediately.
Defer robot installation, motion arbitration, action execution, networking,
onboard ASR, LLMs, speaker identification and vocabulary tuning.

## Decisions

### Separate projects, one compatibility boundary

The [Python plan](tasks.md) ends with a tested listener, a documented
stream and small synthetic examples. Codex implements that plan inside
`denise-vr`. The examples are data, including expected outcomes for
manual comparison. There is no Python command interpreter.

The [C++ learning plan](#cpp-learning-plan) belongs to the project owner.
The owner creates and maintains `../denise-brain`, including its Git and
OpenSpec roots, AGENTS.md, build, source, configuration, tests and docs.
Both projects build and test independently. The owner can start the first
exercise immediately with plain text. Neither checkout requires the other.

Use a local pipe on the Studio so that files and stdin support the same
replay path. No daemon, HTTP server or binding between C++ and Python.
An eventual split across machines will require a separately reviewed,
authenticated transport and freshness policy. A Unix pipe works only
when both processes are on the same host.

### Two separate checks for “Denise”

During today's owner-started SSH tests, all microphone audio reaches the
Studio. Silero finds speech there. A text check after transcription cannot
reduce that traffic. The separate [onboard wake-word evaluation](../evaluate-onboard-wake-word/proposal.md)
will simulate detecting “Denise” at the microphone and forwarding only a
bounded utterance, including the buffered beginning of the name.

The acoustic check decides when to send audio. The interpreter still
decides whether the transcript starts with “Denise” and contains one
complete command. Turbo can miss the name even after a correct trigger.
Preserve its actual output and reject “sit down” alone in either path.
The v1 event, local pipe and C++ exercises stay the same. The interpreter
needs no audio, wake detector, trigger flag or listening state.

### Version 1 stream

Add `--language en` and `--output jsonl` to `acoustic listen` independently.
Pass the selected language to the existing local Turbo setup, leaving
`turbo()` and all other callers on automatic selection. Keep diagnostics
on stderr, including model and SSH status. Use a dedicated event writer
only for the opt-in live path. Preserve the text and recording paths.

Example input and corresponding output, each a single UTF-8 line with LF.

```json
{"v":1,"session":"0123456789abcdef0123456789abcdef","seq":1,"mode":"en","text":"Denise, sit down.","start":24000,"end":120000,"capped":false,"model":"large-v3-turbo-fp16","detector":"silero","rms_dbfs":-58.7,"peak_dbfs":-39.2,"decode_ms":409.5,"gaps":0,"dropped":0}
```

```json
{"v":1,"session":"0123456789abcdef0123456789abcdef","seq":1,"dry_run":true,"decision":"matched","intent":"sit","reason":null}
```

All input fields are required. Extra fields are ignored within version 1.
Reject duplicate keys, nested objects or arrays, invalid UTF-8, nonfinite
numbers and unsupported types or versions. Cap a complete wire line at
16,384 bytes including LF. Limit decoded text to 4,096 UTF-8 bytes. Reject
oversize output as a loss without truncating the text. The consumer reads
with bounded storage and drains a bad line through LF. Reject an
unterminated final fragment. Never include rejected input in errors.

| Fields | Meaning |
| --- | --- |
| `v`, `session`, `seq` | Integer version, random 32 lowercase hex characters per listener process, positive increasing integer assigned to each finalized phrase before enqueue. Gaps are allowed. |
| `mode`, `text`, `capped` | Requested decoder mode (`en` or `auto`), final string including possible empty text, Boolean duration-cap flag. Forcing English cannot establish that the speaker used English. |
| `start`, `end` | Nonnegative integer sample offsets, start inclusive and end exclusive at 48 kHz from capture start, with end greater than start. |
| `model`, `detector` | Fixed model ID shown above and `rms` or `silero`. |
| `rms_dbfs`, `peak_dbfs` | Finite phrase levels at or below zero, both null for digital silence. Compute from normalized phrase samples before resampling. |
| `decode_ms`, `gaps`, `dropped` | Nonnegative finite decoder duration and nonnegative cumulative integer counts of receiver gaps over 100 ms and dropped phrases observed at emission. Gaps cannot establish packet loss. |

Bound counters and offsets to signed 64-bit range. Preserve the existing
two-phrase queue. Count both queue and oversize losses, report totals on
stderr at teardown and stop capture through the existing cleanup path on
pipe failure. In JSONL mode print the session ID and elapsed-time origin
on stderr at the first audio block so a completely missed attempt can be
annotated even if the listener emits no events. Use a fresh consumer process
per session, lock to the first valid session and reject any session switch
or non-increasing sequence. This keeps state constant in size. Advance the
sequence on every valid record, including rejected speech.

<a id="cpp-learning-plan"></a>

## C++17 learning plan

You write and run each exercise, including the tests. Choose your own
types, functions and file layout. If you want guidance, ask for a concept
explanation, a hint about a failing case or review of your attempt.
Codex leaves your files untouched and does not provide a finished solution.
Keep progress in your own project. The milestones below are yours.

### 1. Make one decision from text

Start with one complete string and one possible intent, `sit`. A terminal
and a C++17 compiler are enough. Decide what result should represent a
match and how to distinguish rejection reasons. Write your own checks.

| Input | Expected outcome |
| --- | --- |
| Denise, sit down. | Match `sit` |
| Sit down. | Missing wake word |
| Denise. | Missing command |
| Denise, don't sit down. | Unknown command |
| Denise, sit down and dance. | Unknown command |

**Checkpoint.** Explain which of those inputs would fool a substring
search. Run them in different orders and show that no previous input
influences the next one.

### 2. Separate matching from input and output

Use your CMake and GoogleTest target with CTest. Move the
first checks into repeatable tests. Add the other six canonical phrases
from the table below. Decide which punctuation is harmless and why a
question mark matters. Keep all output outside the matching rules.

**Checkpoint.** All seven phrases pass without a microphone or a file.
Show that “DENISE, sit down!” matches, “Denisette, sit down” fails and
two separate inputs “Denise” and “dance” cannot form one command.

### 3. Move the vocabulary into TOML

Introduce toml++ and add the proposed aliases one at a time. Think through
what happens when two spellings become identical after normalization.

**Checkpoint.** Add an alias without recompiling. Test missing entries,
empty phrases, unknown intent IDs and normalized collisions. Explain why
an invalid dictionary must fail before reading commands.

### 4. Read and validate the version 1 events

Bring a copy of the synthetic fixtures into your project and check their
hashes. Introduce nlohmann/json. Work from a single valid event to a
bounded stream. Separate malformed input from a valid phrase that happens
to be unrecognized. Use the [wire format](#version-1-stream) and the
[behavior spec](specs/english-command-interpretation/spec.md) as references.

**Checkpoint.** Replay a valid event twice, a broken line followed by a
valid line, a session change, a sequence gap, an oversized input and an
unfinished last line. Check decisions for capped, empty and automatic-mode
phrases. Explain what state is retained and why the memory bound holds.

### 5. Connect a mock and replay decisions

Decide how to observe what the mock received without storing an entire
session. Write decision output and keep diagnostics separate.

**Checkpoint.** Every match reaches the mock once. Rejections never do.
Compare replay output with the expected decisions. Demonstrate clean EOF,
independent operation without Python and no path to a physical action.

### 6. Diagnose mistakes privately

Introduce logging only after replay works. Use the [privacy rules](#private-debugging)
below to decide which fields are useful. Try one incorrect match, one
false activation and one missed attempt with no event.

**Checkpoint.** Test default no-write behavior, redaction, permissions,
rotation and write failures. Show how to correct an observation without
altering the original or triggering a new decision. Document deletion.

### 7. Check portability

Follow the [target checks](#portability-before-deployment) below. Document
your standalone build and replay steps, including pinned dependencies,
licenses and offline preparation.

**Checkpoint.** Run the same tests on the Mac and ARM64 Linux, compare
decisions, and explain the binary's runtime dependencies and memory use.
When you are ready, move to the [shared check](#shared-integration-check).

## Interpreter reference

The following describes the finished behavior. Use it to check your own
implementation as each milestone becomes relevant.

Use CMake with C++17 required and compiler extensions disabled. Build a
small library with typed events, a configuration loader and deterministic
matching independent of input and output. A single-threaded executable owns
stream validation, the mock, output and optional logs. Keep one event at
a time. Retain only the mock's most recent intent and counters. Avoid an
action queue or scheduler until a real execution contract exists.

Use pinned CMake dependencies for toml++, nlohmann/json, spdlog and
test-only GoogleTest. Record versions, checksums and licenses. Provision
dependencies once and support offline rebuilds from the prepared cache.
Keep JSON, log sinks and file paths out of the matcher. Configure CTest
with the same synthetic cases on both targets.

Start with `config/commands.toml` containing a version, English mode,
wake word and a phrase array for each of these fixed intent IDs.

| ID | English phrases |
| --- | --- |
| `sit` | sit down, sit |
| `stand` | stand up, stand |
| `yes` | say yes, nod |
| `no` | say no |
| `follow` | follow me |
| `dance` | dance, let's dance |
| `come` | come here, come to me |

Version the initial aliases as proposals. Each first phrase comes from the
[existing command prompts](../../../src/denise_vr/benchmark/prompts.py).
Validate the dictionary once, rejecting unknown keys, missing or empty
entries, collisions, duplicate aliases and unsupported intent IDs. Restrict
configuration to data. No shell commands or robot method names.

Use the same normalization on configured phrases and text. Fold ASCII
case, convert curly apostrophes to straight ones, treat commas and ASCII
whitespace as word boundaries, collapse spaces and remove trailing periods
or exclamation marks. Preserve apostrophes, negations and question marks.
Reject unsupported punctuation or characters for matching. Require the
first complete token to be `denise`. Keep the rest of that event intact,
including the words before and after any match. Never concatenate events.

### Candidate extraction and the final decision

The owner’s C++ library finds dictionary phrases at whole-token boundaries.
A regular expression can locate a phrase. A hit alone cannot authorize a
match. Choose the longest phrase among nested aliases for the same intent
at one occurrence, regardless of dictionary order. For example, “sit down”
wins over “sit”. Reject other ambiguous overlaps or multiple occurrences,
including repeated commands, before calling any model.

For a single candidate retain its intent ID, configured phrase and half-open
UTF-8 byte span in the normalized text after the name. Preserve negation,
questions and additional clauses. The [classifier contract](../add-intent-validation/design.md#scoring-contract)
defines the inputs. These are internal values and do not change v1 JSONL.

| After the wake word | Candidate | Baseline result | Later evaluation |
| --- | --- | --- | --- |
| sit down | `sit` | Match | Score the complete request |
| could you sit down? | `sit` | Unknown command | Test a polite request |
| should I sit down? | `sit` | Unknown command | Test a question about the speaker |
| don't sit down | `sit` | Unknown command | Test negation as a negative example |
| sit down and stand up | Multiple | Unknown command | Reject before scoring |
| have a seat | None | Unknown command | Eligible for offline discovery only |

The standalone baseline accepts only an exact complete configured phrase.
A question such as “Denise, dance?” remains unknown. The first evaluation
observes scores alongside that baseline without changing a decision. Codex
owns the separate classifier, including its native scorer. The owner decides
when to integrate it and controls all thresholds and mock decisions.
A rejected candidate, failed score or ambiguous match ends processing.
Only an eligible phrase with zero candidates may reach later discovery.
Review suggestions manually before changing the dictionary.

### Decision output

Emit one flushed JSON decision per input. Unmatched decisions use
`decision=rejected`, `intent=null` and a stable reason. Check in order
for `oversize`, `invalid_event`, `unsupported_version`, `wrong_session`,
`stale_sequence`, `unsupported_mode`, `capped`, `empty`, `missing_wake`,
`missing_command` and `unknown_command`. Use null identifiers when input
cannot be trusted. Only a match calls the in-memory mock. No execution
switch exists.

### Private debugging

Skip file logging unless `--log-dir` names an owner-only directory outside
Git. Require that option for `--log-transcripts`. Use private file permissions
(0700 directory, 0600 files), reject symlink destinations and rotate at
5 MiB with three files total per log family. Exit visibly on requested log
failure. Log only validated fields, never entire input objects. Default
event logs include relative time, session and sequence, model and detector,
source interval, levels, counters, decode and interpretation time, decision,
wake outcome, reason and dictionary version. No audio. Keep transcripts out
of decisions and diagnostics unless explicitly enabled in the private log.

Use a separate offline annotation command in the brain CLI. Append either a
correction keyed by session and sequence or a missed attempt keyed by session
and elapsed time from capture start. Allow the seven expected IDs and
`none` for false activations. Preserve original events. Annotations never
enter the command stream. Document deletion of active and rotated logs.

### Shared integration check

Once the owner requests integration, verify the fixture hashes in both
repositories, then pipe offline fixture-driven listener output into the
owner's executable on the Studio. Check decision IDs and reasons, exit
statuses and cleanup if either side exits early. Record both revisions
and fixture hashes. No SSH or hardware is needed. If a case differs, trace
it together with the owner retaining responsibility for all edits in `denise-brain`.

For a later, owner-started stationary test
on the Studio, an example invocation from the VR checkout is

```sh
set -o pipefail
uv run --offline --extra silero denise-vr acoustic listen \
  --target denise --shared --buffer-profile short --detector silero \
  --language en --output jsonl |
  ../denise-brain/build/denise-brain --config ../denise-brain/config/commands.toml \
    --log-dir "$HOME/Library/Application Support/denise-brain/logs"
```

Use the existing [authenticated session procedure](../../../ACOUSTICS.md#open-one-authenticated-connection-on-the-studio).
Label test runs manually by stationary condition and background. Record
test duration and expected attempts separately, including intervals with
no commands. Repeat all seven prompts under quiet, bird and household
speech conditions when available. Count correct, wrong, rejected and missed
attempts, false matches per no-command minute and median/p95 decode time.
Review errors before adding aliases and reserve a fresh session to retest.
The live trial is optional follow-up and requires separate owner participation.

### Portability before deployment

Exercise native macOS Clang and ARM64 Linux GCC or Clang builds with release
settings. Run the Linux suite in a native or emulated ARM64 Linux environment,
identify which was used and verify the binary target and linked libraries.
Measure executable size and peak memory on a long synthetic replay. Keep
resource measurements separate from actual board performance.

MicroDuck's [tagged build configuration](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/.cargo/config.toml)
targets AArch64 Linux. Its [architecture notes](https://github.com/pollen-robotics/microduck/blob/daemon-v0.25.1/docs/design/architecture.md)
describe a read-only root. Before any future deployment verify Denise's
installed runtime, C++ library compatibility, resource headroom, writable
storage and supported application lifecycle. No installation path or
specific robot behavior is assumed.

## Risks / Trade-offs

- Exact matching misses natural variants. Use reviewed corrections to decide which aliases to add.
- Other voices can say a valid command. The wake word provides no speaker authentication. The mock keeps false matches observable without action.
- An English decoder can transcribe non-English speech as English. Include distractors and review false matches.
- Independent releases can drift. Check both copies of the versioned fixtures before integration and reject unsupported versions.

## Migration Plan

Ship the optional listener flags without requiring the brain. The owner
builds and tests the sibling CLI independently before the shared check.
Returning to the existing listener command removes the consumer
and restores plain bilingual output. No changes to saved audio or firmware.
