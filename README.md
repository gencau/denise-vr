# denise-vr

Transcribe microphone speech in French and English on an Apple silicon Mac.
The app prints text only. Local transcription and model benchmarks use no robot.
See the [acoustic field guide](ACOUSTICS.md) for optional audio-only capture from Denise.

## Setup

From the repository root on either Mac, install uv if needed and create the locked environment.

```sh
brew install uv
uv python install 3.12
uv sync --locked
uv run python --version
```

Python 3.12 stays separate from the system Python. Use a native arm64 terminal.

## Microphone

List devices without recording with `uv run --offline python -m sounddevice`.
The default input is marked with `>` or `*`. To use another input, set
`device` in your TOML file to its name or numeric index. Prefer a unique
name because indices can change. On the Studio, check for a connected input.

On first use, allow the host app (Terminal or your IDE) to access the microphone.
If access is denied, enable it in **System Settings → Privacy & Security →
Microphone**, then reopen the host. Check the selected input and level under
**Sound → Input** if speech is missing.

## Prepare Whisper once per Mac

Download the [multilingual small checkpoint](https://huggingface.co/mlx-community/whisper-small-mlx)
(about 481 MB) while online.

```sh
uv run hf download mlx-community/whisper-small-mlx config.json weights.npz --local-dir models/whisper-small-mlx
```

The weights stay in the ignored `models/` directory. Listening requires the local
files and will fail before capture if they are missing. Repeat the download if needed.

## Listen

```sh
uv run --offline denise-vr transcribe
```

Wait for **Listening on** before speaking. A 600 ms pause ends a phrase.
Continuous speech is split every ten seconds, which can split a word. Press
**Ctrl-C** to stop and discard unfinished speech. If decoding falls behind,
the app warns and drops the oldest queued phrase to stay near live speech.

By default, Whisper detects the language afresh for each phrase. Short phrases
can be misidentified. For a French session, including Québec French, change
`language` to `"fr"` in your copy. For English, use `"en"`.

```sh
cp -n denise-vr.example.toml denise-vr.toml
# Edit denise-vr.toml, then run
uv run --offline denise-vr transcribe --config denise-vr.toml
```

An explicit model path is relative to the TOML file. Without one, start from
the repository root. Lower `threshold` if speech is missed, or raise it if
room noise repeatedly produces text. This is an energy gate, so loud sounds
can also start a phrase.

Audio stays in memory. The app writes only final text to stdout and status
and errors to stderr. It saves no recordings or transcript files. Terminal
scrollback, shell redirection and any tool running the command can retain text.
The app uses local MLX Whisper and does not contact Denise.

## Check the installation

Run `uv run --offline pytest` for automated checks with fake devices and
generated audio. No downloaded model or microphone permission is needed.

For a live check, use a quiet room and the same input on each run.

1. Start in `auto`. Wait silently for five seconds and check for no output.
2. Say “Il fait frette à matin”, pause for a second, then say “It's cold this
   morning”. Check the order and original languages. Try “Denise, dis oui”
   and “Denise, say yes”. Each should produce text only.
3. Speak continuously for over ten seconds. Check that text appears before
   you stop and that the remainder is printed after a pause.
4. Stop with Ctrl-C. Check that the microphone indicator clears and there is
   no traceback. Repeat the short phrases in their respective fixed modes.
5. Note the device, missing or incorrect words, and time from the end of
   speech to display. Measure warm runs separately from startup.

### Recognition limits

Whisper gets a short bilingual hint for the spelling of Denise. It can
still mishear short commands, especially in Québec French. Try fixed French
for a French-only session. The app ignores bursts with under 60 ms of
above-threshold sound and warns if it skips a highly repetitive result
after retries. That safeguard can also affect intentional repetition.

## Private speech benchmark

Only the separate benchmark recorder saves speech. Accepted WAVs, the reference
manifest and comparison reports stay in an owner-only session folder under
`~/Library/Application Support/denise-vr/benchmarks/`, outside Git. Reports
contain transcript text. Treat the entire folder as private. The app keeps it
until you remove it. To delete a session, stop recording or replay, use Finder’s
**Go → Go to Folder** with the path above and move that session folder to Trash.

### Record or resume

Run `uv run --offline denise-vr benchmark record owner-01` in an interactive
terminal. Optionally add `--config denise-vr.toml` for the device and threshold.
Use a quiet room and a consistent distance from the microphone.

For each of the 22 alternating prompts, press Enter to start. Wait for
**Recording**, read the line as written, then press Enter to stop within ten
seconds. The microphone closes before review. Press **a** followed by Enter
to save, Enter to discard and retry, or **q** followed by Enter to quit.
Ctrl-C cancels the current recording. The same session name resumes at the
next prompt. Use a new name for a different set of takes.

### Prepare the three local models

From the repository root, use the following revisions for the comparison.
The small checkpoint from setup can be reused if it matches. The two larger
models need about 4.7 GB of additional space. Only this preparation step
requires internet access.

```sh
uv run hf download mlx-community/whisper-small-mlx config.json weights.npz --revision 45f3915923c7a79a5a5b5a7d909d39aeb0e5630e --local-dir models/whisper-small-mlx
uv run hf download mlx-community/whisper-large-v3-turbo config.json weights.safetensors --revision a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb --local-dir models/whisper-large-v3-turbo
uv run hf download mlx-community/whisper-large-v3-mlx config.json weights.npz --revision 49e6aa286ad60c14352c404340ded53710378a11 --local-dir models/whisper-large-v3-mlx
```

### Compare offline

Run `uv run --offline denise-vr benchmark run owner-01` from this directory.
Replay never opens the microphone. Six fresh processes run one at a time.
Each model gets the same 16 kHz samples with automatic detection, then with
the known French or English language for each clip. The script verifies local
checkpoint and WAV fingerprints before starting.

Timings in milliseconds separate model preparation, a first decode on the
first clip, and warm decoding of the full set. The median and slowest warm
times exclude the warm-up, audio capture, silence timeout, file reads and
resampling. They measure offline recognition. Peak MLX allocation includes
model loading and decoding, reported in bytes in JSON and MiB on screen.
Whole-system RAM usage can be higher.

### Read the results

The table separates French and English. **Hits** counts exact command matches
out of seven per language. **WER** is the total number of inserted, deleted
or substituted words divided by the number of reference words across all
eleven clips in that language. Lower is better. A blank result loses every
reference word. Case and punctuation are ignored, accents are preserved and
hyphens and apostrophes separate words. For example, “dis-oui” matches
“dis oui” while “à si” differs from “assis”.

Each complete run creates a new private JSON report with the reference and
recognized words, settings, host, software versions and fingerprints. Use
automatic mode to compare mixed-language performance. Fixed mode assumes the
correct language is known. Check the individual errors before choosing a model,
especially for opposite commands. A single speaker and one take per prompt
give a small sample. Recheck close results on a fresh set. The benchmark
does not change the live default.

### Measure repeatability

```sh
uv run --offline denise-vr benchmark repeat owner-01
```

Use a complete recording session. This command replays the same 22 clips
with seeds 42 through 46 for each of the three models in automatic and
fixed-language modes. The six configurations rotate their starting order
between seeds. Each of the 30 workers loads one model and warms up once,
then resets its seed before scoring. This produces 660 observations of 22
recordings. The existing `benchmark run` command still does one 132-result
comparison. Neither replay command opens the microphone.

The summary groups results by model, language mode and spoken language.
The private `repeat-*.json` file includes execution order, fingerprints,
settings, per-seed results and per-clip details. Older reports are preserved.

- **Exact** uses normalized command words. **Equiv** additionally accepts
  three whole French phrases. Version 1 maps “Denise dit oui”, “Denise dit
  non” and “Denise vient ici” to “Denise dis oui”, “Denise dis non” and
  “Denise viens ici” respectively. These rules came from owner-01, so its
  equivalent scores are exploratory. They never change transcripts or WER.
- Each seed contributes one WER across 11 clips and two command accuracy
  rates across seven commands per language. The display shows their means
  and sample standard deviations in percentage points across the five seeds.
- **Stable** counts clips with identical normalized transcripts in all five
  trials, including empty results. A consistently wrong output is stable.
  The report also gives the share of trials producing the most common text.
- **Retries** counts positive-temperature decoder calls, including attempts
  that yielded no text. One clip may cause multiple retries. With zero
  retries, the seeds never exercised sampling. Zero observed variation says
  little about how the decoder would behave on harder clips.
- The latency pairs show the median and nearest-rank 95th percentile of warm
  offline decode times for all 110 observations and for 70 command observations
  per model and mode. They exclude startup and the pause before live decoding.

For a later check of speech variability, keep the same rules, Mac, models and
microphone. If you want to collect new takes, change the speaking pace for
owner-02. For owner-03, return to normal pace and change the microphone
distance. Start each recording only when ready. Run each replay after all
22 takes in its session have been accepted.

```sh
uv run --offline denise-vr benchmark record owner-02
uv run --offline denise-vr benchmark repeat owner-02
uv run --offline denise-vr benchmark record owner-03
uv run --offline denise-vr benchmark repeat owner-03
```

Compare the three reports side by side. Keep variation between sessions
separate from seed variation within each session.
