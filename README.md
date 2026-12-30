# denise-vr

Transcribe microphone speech in French and English on an Apple silicon Mac.
The app prints text only. It has no wake word, robot connection or action handler.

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
