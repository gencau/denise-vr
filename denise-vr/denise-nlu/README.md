# Denise NLU

An offline experiment for one question. Given a dictionary hit in an English
utterance addressed to Denise, is the speaker requesting that action?
The scorer never chooses an action. The existing v1 listener and interpreter
can run without this project.

## Prepare once

From this directory, use Python 3.12 and uv. Only the first sync needs
access to the package index. The lock file and local uv cache allow an
offline rebuild on the same platform. Prepare each Mac separately.

```sh
uv sync --locked
uv sync --locked --offline
uv run --locked --offline pytest -q
```

The experiment uses synthetic text only. Neither tests nor training require
audio hardware, transcription dependencies, or the brain project.

## Labeling

See [synthetic fixtures](fixtures/examples.jsonl). The brain removes the leading
wake word, folds ASCII case, normalizes apostrophes and spacing, and keeps question
marks. The word range is [start_byte, end_byte) in that UTF-8 text. Supply the
longest nested alias for a single hit. In “sit down”, select both words.
Candidate IDs are lowercase ASCII identifiers. The brain verifies the ID
against its dictionary. A positive label means the speaker requests precisely
that action. Negations, quoted speech, unrelated questions and unsupported
modifiers are negative. Hold ambiguous labels for manual review. A person
can ask Denise politely in question form. The v1 baseline alone cannot label it.

## Features

Use normalized lowercase English. Words contain ASCII letters, digits and
non-ASCII characters with internal ASCII apostrophes. Keep `?` tokens, split
other ASCII punctuation and preserve short words. A caller converts curly
apostrophes before scoring. The reserved marker `@` is inserted after
tokenization so a speaker cannot supply it. Use `f:` for original tokens and
`m:` for masked tokens. Join adjacent pairs with one space within a channel.
Use raw counts times 1 + ln((1 + document count)/(1 + document frequency)),
then normalize the entire vector to unit L2 length. Skip unseen features.
Abstain when the vector is empty. Intent IDs never become features.

## Evaluation and privacy

The [v2 recipe](denise_nlu/usage.py) weights requests toward everyday use.
Bare commands get 65% of the positive training weight, short variations 25%
and longer requests 10%. The two classes have equal total weight. These
are assumptions until reviewed household examples become available.
The [v2 results](RESULTS-v2.md) separate familiar commands, new wording,
held-out intents and the original pilot challenges. The baseline checks
complete phrase equality. The software rejects session, speaker or
template overlap between partitions.

Only synthetic inputs are supported. No scan of recordings, logs or home
directories occurs. The default evaluation returns aggregate counts,
training settings and synthetic split identifiers. The export uses an
ignored local artifacts directory. Delete that directory to discard model,
vectors and generated reports. No command installs or enables a live policy.

Reusing private text would require a separate, explicit owner opt-in and
a reviewed import path. Keep any future private dataset, split keys, model
vocabulary, example-level scores and traces in an owner-only directory outside
Git (0700 directory, 0600 files). Delete all derived copies with their source
when withdrawing consent. Share only aggregate counts. Opting into interpreter
diagnostics alone grants no training permission.

## Train and export

```sh
uv run --locked --offline python -m denise_nlu.export
```

The default export is **synthetic-v2**. The brain can keep loading
`denise-vr/denise-nlu/artifacts/combined.nlu` from the workspace root.
Restart the process after export to load the new weights. The artifacts
directory is ignored by Git, so run the export on each Mac after syncing.
Add `--pilot` to regenerate the original models under
`artifacts/synthetic-v1/` without replacing v2.

The command writes `artifacts/report.json` plus a `.nlu` model and synthetic
reference `.jsonl` vectors for each representation. Each vector includes the
input, sparse indices and weights, signed contributions, logit, score and
threshold result. An unknown vector has a null reference and abstains.

Models are UTF-8 tab-separated text with LF after every line. The header
fields in order are `DNLU1`, `words1`, model version, mode, positive label
`1`, feature count and intercept. Each row gives the zero-based consecutive
index, unique feature name, IDF and coefficient. Numeric values use 17
significant decimal digits. Limits are 8 MiB, 65,536 features, IDF in [1,100]
and absolute coefficient or intercept at most one million. The file contains
no code or serialized Python objects.

## Reading the C++ scorer

Start with the [public types](include/denise_nlu/scorer.hpp), then follow
[the implementation](src/scorer.cpp) in two passes. Loading builds the
vocabulary once. Scoring uses that vocabulary for each independent request.

### Loading a model

| Function | Responsibility |
| --- | --- |
| `Scorer::load` | Check file size before allocating memory, read the bytes and pass them to the parser. |
| `Scorer::loadBytes` | Check the header, feature order, names, and numeric parameters. Publish the lookup table only when every row passes. |
| `readModelRow` | Consume one line of the buffer and return views into its columns. The array size determines whether the parser expects seven header fields or four feature fields. |
| `parseParameter` | Read one finite number within the allowed range. Reject a valid number followed by extra characters. |
| `isValidIdentifier` | Check the spelling of an intent ID or model version. Only versions may start with a digit or contain hyphens. |
| `isValidText` | Check UTF-8 sequence lengths, continuation bytes and Unicode limits. Reject ASCII control characters. |

### Following one request

Suppose the brain supplies `don't sit down`, intent ID `sit` and phrase
`sit down`. The byte range starts at 6 and ends just past the last letter
at 14. The C++ fields `startByte` and `endByte` correspond to the JSON
keys `start_byte` and `end_byte`. A character like `é` occupies two UTF-8 bytes, so use byte offsets
throughout. The scorer borrows the caller's strings for the duration of
the call. It never searches for a different occurrence.

1. **Find the words.** `tokenize` uses `isWordByte`, `isLowercaseLetter`
   and `isDecimalDigit` to recognize words. The apostrophe stays inside
   `don't`. A question mark would be a separate token.
2. **Check the range.** `isCompletePhrase` compares the selected bytes
   with the phrase and checks both token boundaries. This catches a range
   that selects `sit` inside `unsit`.
3. **Represent the context.** In `Scorer::score`, the local helper
   `countChannel` generates the features below. The masked channel emits
   one marker for the entire phrase, so the same context can also describe
   `don't stand up`. The combined model uses both rows.

| Channel | Single words | Adjacent pairs |
| --- | --- | --- |
| Full | `f:don't`, `f:sit`, `f:down` | `f:don't sit`, `f:sit down` |
| Masked | `m:don't`, `m:@` | `m:don't @` |

4. **Count known features.** `countFeature` looks up each name and counts
   only those present in the model. If none are known, the scorer returns
   `Error::noFeatures`. Returning zero would incorrectly signal strong
   evidence against the request.
5. **Compute the score.** Multiply each count by its IDF and divide by the
   length of the whole vector. For example, raw weights 3 and 4 have length
   5 and become 0.6 and 0.8. Multiply each normalized weight by its learned
   coefficient and add the contributions to the intercept. This sum is
   `Trace::linear`. The `sigmoid` function maps the sum to a score between
   zero and one. A sum of zero maps to 0.5.

The [consumer test](tests/native.cpp) uses a two-feature model you can check
by hand. The [probe](tests/probe.cpp) exposes intermediate values for Python
comparisons. The [benchmark](tests/benchmark.cpp) measures native calls
without the extra tracing work.

### C++ conventions

Use lower camelCase for C++ namespaces, functions, variables, members and
enumerators. Use PascalCase for types. Include units where helpful, as in `startByte`
or `loadMicroseconds`. Put braces on their own lines, including for short
control blocks and initializer lists. Document each function and explain the
reason for non-obvious parsing rules or calculations near the relevant code.

## Native scoring and parity

The library requires a C++17 compiler and CMake 3.16+. Native tests use no
Python or network. Run the last command after the Python export above.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
ctest --test-dir build --output-on-failure
uv run --locked --offline python -m denise_nlu.verify
```

Use `add_subdirectory(<path-to-denise-nlu> <build-directory>)` in a consumer
and link its library target to `denise::nlu`. Include
[`<denise_nlu/scorer.hpp>`](include/denise_nlu/scorer.hpp).
The [native consumer test](tests/native.cpp) demonstrates the interface.
Load one `deniseNlu::Scorer` from a selected local model using `load(path)`. Check the
boolean result. A failed reload clears the model. The five fields of
`deniseNlu::Candidate` use borrowed text and byte offsets, valid through the call.
`score` returns a version and optional score. Treat an error as unavailable.
No model selects a command, initiates discovery or makes a final decision.

The parity probe compares indices exactly and uses 1e-8 absolute tolerance
on normalized weights, linear score and sigmoid output. Threshold outcomes
must agree even within tolerance. The probe is for fixed synthetic test
vectors only. It is unnecessary for linking or normal inference.

## Results

Read the [v2 results](RESULTS-v2.md) and [first pilot](RESULTS.md) before interpreting a score. On macOS
or Linux run `for m in artifacts/*.nlu; do build/nlu_benchmark "$m"; done`
after export and the standalone build. The timing excludes the brain and
transcription. No threshold is recommended for live use.
