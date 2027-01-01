# Transcription events v1

These examples contain invented text and measurements. Read one file at a
time, starting a fresh consumer per session. No robot, models, SSH or
Python package is required. Start with the first line of [english.jsonl](english.jsonl)
and compare it with the first line of [english.expected.jsonl](english.expected.jsonl).
[auto.jsonl](auto.jsonl) shows a separate automatic-language session.

## Listener output

Each finalized, decoded phrase produces one UTF-8 JSON object on stdout,
immediately flushed and terminated by LF. The limit is 16,384 bytes including
LF. Embedded newlines are escaped. Text alone has a 4,096-byte UTF-8 limit
before JSON escaping. An event exceeding either limit is dropped in full.
All fields are required. Accept additional scalar fields in v1. Duplicate
keys, nested containers, invalid UTF-8 and nonfinite numbers are invalid.
Counters and offsets fit in signed 64-bit integers.

| Field | Type and meaning |
| --- | --- |
| `v` | Integer 1 |
| `session` | String of 32 lowercase hex characters, generated per listener run |
| `seq` | Positive integer allocated in capture order before enqueue, starting at 1. Skips are possible. |
| `mode` | Requested decoding mode, `en` or `auto`. This field makes no claim about the language spoken. |
| `text` | Final string, possibly empty. Silence without a detected phrase generates no line. |
| `start`, `end` | Nonnegative sample offsets at 48 kHz, from the first captured block. Start inclusive, end exclusive and greater than start. Includes any detector padding from the recording. |
| `capped` | Boolean indicating the phrase duration limit was reached |
| `model` | String `large-v3-turbo-fp16` |
| `detector` | String `rms` or `silero` |
| `rms_dbfs`, `peak_dbfs` | Finite numbers at or below zero for the original phrase before resampling, both null for digital silence |
| `decode_ms` | Nonnegative elapsed milliseconds for this decoder call, excluding the queue and resampling |
| `gaps` | Cumulative count of intervals over 100 ms between arriving audio blocks. This alone cannot establish packet loss. |
| `dropped` | Cumulative count of finalized phrases lost to the bounded queue or either size limit |

Counters reflect observations by emission time. A drop can be counted
before its missing sequence number becomes apparent. Session start and
final counters go to stderr, along with all other diagnostics.

## Expected decisions

Files ending in `.expected.jsonl` are **reference data** for the separate
interpreter. The Python listener emits only transcription events. Compare
parsed objects in order, ignoring object key order. Each decision carries
`v`, `session` and `seq` from the event and `dry_run` set to true. A match
has `decision` set to `matched`, one `intent` string and a null `reason`.
A rejection has `decision` set to `rejected`, a null `intent` and a reason
string. Untrustworthy identifiers are null.

The seven canonical English prompts come first. Later examples include a
split wake word and command, negation, multiple commands, a question,
an alias, escaped text, an empty decode and a duration cap. Automatic
mode is ineligible even for English words. No decision can move Denise.

## Copy and verify offline

Copy this directory as a unit to your own fixtures location. From inside
either copy run the command below. The manifest covers every input and
expected-output file. Keep the original manifest for comparisons.

```sh
shasum -a 256 -c SHA256SUMS
```

For a first look, compare the two lines printed by these commands.

```sh
head -n 1 english.jsonl
head -n 1 english.expected.jsonl
```

[invalid-stream.txt](invalid-stream.txt) is deliberately **not** a valid
JSON Lines file. Use it as a separate recovery test. Its five lines are
broken JSON, a valid event, a duplicate, a valid event after a sequence
gap and an out-of-order record. See [the corresponding decisions](invalid-stream.expected.jsonl).
The listener never emits this test stream.
