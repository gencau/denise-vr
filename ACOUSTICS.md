# Denise microphone field guide

Run these commands on the Studio from the repository root after the README setup. Only the owner starts a hardware session. The three remote commands are `acoustic check`, `acoustic listen` and `acoustic record`. Each needs an explicit trusted SSH target. Local transcription, automated tests and replay never contact Denise. The application has no discovery, camera, motion, mixer or service-management path. Only you operate Denise using her usual controls. Stop if her behavior changes.

## Optional Silero setup

RMS is still the default and needs no detector model. To try Silero on either
Mac, run these once from the project root while online.

```sh
uv sync --locked --extra silero
uv run --locked --extra silero scripts/prepare_silero.py
```

The script extracts the ONNX file from the Silero VAD 6.3 wheel into ignored
`models/silero-vad/`. It checks SHA-256
`f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31`
and runs a silent frame on the CPU. Rerun to verify an existing file offline.
If verification fails, move the invalid file aside before preparing a fresh copy.
No detector or transcription command downloads a model or requires PyTorch.
Use `uv run --offline --extra silero` for Silero commands, including after a
plain `uv sync` which can remove optional dependencies.

On `check`, `listen` and `record`, omitting `--detector` selects `rms`.
Only RMS accepts `--threshold`. Silero runs directly on the incoming audio
at 16 kHz on the Mac CPU. It starts at a speech probability of 0.5 and
releases below 0.35. It requires 250 ms of speech and 600 ms of quiet,
rounded up to whole 32 ms frames. It includes 200 ms of available pre-roll
and caps speech at ten seconds. An open tail is never padded for decoding.
The decoder still receives the original audio resampled for Turbo.

After opening the shared connection below, the owner can try these commands.
Check reports active frames and peak speech probability without loading Whisper.

```sh
uv run --offline --extra silero denise-vr acoustic check --target denise --shared --buffer-profile short --detector silero
uv run --offline --extra silero denise-vr acoustic listen --target denise --shared --buffer-profile short --detector silero
```

## Open one authenticated connection on the Studio

Replace `denise` throughout with the trusted SSH alias on the **same Mac** that
will run the acoustic commands. If `.local` fails, point the alias's `HostName`
at Denise's current Wi-Fi IP and set the correct `User`. Verify the host key
before use. Stop on any unexpected key change. Use a direct LAN connection
without forced commands or proxies and keep `~/.ssh` private to your account.

In Terminal, start a dedicated OpenSSH master and check that it is running.
Enter Denise's login password at the SSH prompt only. The master opens no
remote shell and starts no recording.

```sh
ssh -MNf -a -x -S '~/.ssh/denise-vr-%C' -o ControlPersist=10m \
  -o StrictHostKeyChecking=yes -o ClearAllForwardings=yes denise
ssh -S '~/.ssh/denise-vr-%C' -O check denise
```

OpenSSH expands `%C` to identify the connection. The three remote commands
below use `--shared` to require this master. No password goes through Python.
If the master is missing or expires, capture stops. Check the session and
restart it if needed, then resume the same recording session. If you already
use working noninteractive SSH credentials, skip this setup and omit
`--shared` to use a separate connection for each capture.

The master allows other processes under your Mac account to use the login.
It expires after ten idle minutes. **Close it when finished** with the
following command after stopping any active capture.

```sh
ssh -S '~/.ssh/denise-vr-%C' -O exit denise
```

## Check audio first

```sh
uv run --offline denise-vr acoustic check --target denise --shared
```

After **Receiving**, listen for room noise for two seconds and then speak.
The check requests five seconds of mono PCM16 at 48 kHz over SSH. It stores
nothing. Look for a plausible RMS and peak in dBFS, zero full-scale samples
and few arrival gaps over 100 ms. Repeat in quiet and compare the levels.
Digital silence means bytes arrived but every sample was zero. An empty stream
indicates a capture or transport problem. A delivery gap may reflect buffering.
The raw stream has no source clock or sequence numbers.

### Calibrate the face microphone

The Studio applies a linear RMS threshold to each 20 ms block. The initial
Denise setting is `0.0005` (−66.02 dBFS). The Mac microphone still defaults
to `0.01` (−40 dBFS). No gain or noise suppression is applied. The first
stationary measurements were −72.94 dBFS quiet and −59.87 dBFS with speech.
Whole-take RMS and sample peak alone cannot predict which blocks will pass.
Check the maximum block RMS, active block count and completed phrases.

Run each check once in quiet and once with the same short phrase at 1 m.
Leave at least 600 ms of silence after speaking. Repeat under similar conditions.

```sh
uv run --offline denise-vr acoustic check --target denise --shared --timing
uv run --offline denise-vr acoustic check --target denise --shared --timing --buffer-profile short
```

The first command preserves the original capture parameters. The second
requests a 20 ms period and an 80 ms buffer for this `arecord` process only.
The device may negotiate other timings or reject the request. An overrun
invalidates the take. Omit the flag to return to the original profile.
No system settings, firmware or files on Denise change.

`--timing` prints arrival offsets relative to the first completed block and
the number of blocks delivered together. For example, `250.0/12` means 12
blocks became available in a read 250 ms after the first. Compare the largest
gap, number of gaps over 100 ms and median duration of those long gaps.
Repeated gaps can reflect buffering anywhere along the path. These measures
do not establish loss or end-to-end latency. Keep the short profile only if
delivery improves consistently without overruns or truncated takes.

Look for zero completed phrases in quiet and one per spoken prompt. A phrase
still open at the end may need more trailing silence. Adjust `--threshold`
between 0 (exclusive) and 1 if necessary. Recheck walking noise separately.
Use the same threshold and buffer profile for `check`, `listen` and `record`.
Flags apply to one invocation. The defaults are `--threshold 0.0005` and
`--buffer-profile default`.

## Listen on the Studio

Prepare only the pinned [Turbo weights from the README](README.md#prepare-the-three-local-models)
and config in `models/whisper-large-v3-turbo`. Run from the project root.

```sh
uv run --offline denise-vr acoustic listen --target denise --shared
```

Listen, record and replay select FP16 Turbo explicitly. They ignore the local microphone
TOML and never download a model. Wait for **Receiving**, speak French and English,
and leave at least 600 ms between phrases. Transcripts appear on stdout and
diagnostics on stderr. Ctrl-C closes the capture channel and leaves the shared
master available. Check and listen save no audio or text.
Verify that a subsequent check can open and release the microphone.

If SSH fails, verify the alias, Wi-Fi and existing trust and login on the Studio.
Stop on a busy device or a missing `arecord`. The petting detector may already
use the microphone. Do not stop services or change settings. On silence, a stall
or an overrun, inspect the connection and capture conditions before restarting.
Large backlogs drop incoming live phrases and invalidate recording takes.

### English events for a separate interpreter

Start offline with the [version 1 contract and synthetic samples](examples/transcription-v1/README.md).
Compare the first lines of `english.jsonl` and `english.expected.jsonl`.
The second file contains reference decisions for manual comparison.
The Python application only produces transcription events.

From a prepared VR checkout, check the sample files and the listener without
a sibling checkout, microphone, SSH or model weights.

```sh
(cd examples/transcription-v1 && shasum -a 256 -c SHA256SUMS)
uv run --offline --no-sync pytest -q tests/test_transcription_events.py tests/test_acoustic_events.py
```

For a later owner-initiated stationary session on the Studio, prepare
[Silero](#optional-silero-setup), FP16 Turbo and the
[shared connection](#open-one-authenticated-connection-on-the-studio) first.
The following command starts microphone capture and shows transcripts on stdout.

```sh
uv run --offline --extra silero denise-vr acoustic listen \
  --target denise --shared --buffer-profile short --detector silero \
  --language en --output jsonl
```

Only `acoustic listen` accepts these two independent options.
`--language en` requests English decoding even if someone speaks another
language. `--output jsonl` flushes one UTF-8 object per decoded phrase,
including empty results. Keep stderr separate from a pipeline. It carries
the session ID at the first block, warnings and final loss counts.
The receiver counts gaps over 100 ms and drops from its two-phrase queue
or size limits. No event means no decoded phrase. It cannot establish
that nobody spoke.

Use Ctrl-C to stop. A closed pipe stops capture on the next failed write.
The listener saves no files. Redirected output can contain household speech,
so keep any intentional logs private and outside Git. To return to bilingual
plain text, omit both flags or use `--language auto --output text`. The
detector and buffer profile remain independent of those choices.

## Record a condition

Use a new session name for each combination of speaker, motion, background and
distance, detector, threshold and buffer profile. Pseudonyms and short background labels avoid personal details.
Get consent from everyone audible, including background speakers. Keep the
room, surface, orientation, speaker and gain as consistent as possible.
Measure from Denise's face. Omit distance if unknown and note deviations in
your field notes. Walking is only a label. If supervising Denise takes your
attention, stop recording or have a second person run the Studio.

```sh
uv run --offline denise-vr acoustic record still-1m --target denise --shared --speaker owner --motion stationary --background quiet --distance 1
```

- Begin with a stationary pilot at 1 m. Press **n** for 15 seconds of room
  noise. With no speech expected, even silent takes can be retained for review.
- Press **Enter** at a prompt to begin eight seconds of capture. Wait for
  **Receiving**, leave a second of background, say the phrase once, then
  stay quiet. Preserve the trailing audio even if detection fails.
- After capture, **a** accepts the take, **Enter** discards it and **q** exits
  without saving that take. Use **q** at the next prompt to pause after the
  first French and English pair. Repeat the command with identical conditions
  to resume. The microphone is only open during each take.
- For a full condition, collect 22 prompts and aim for four noise takes.
  Use quiet stationary conditions at 0.5, 1 and 2 metres. Compare the 1 m set
  against the same prompts during independently controlled walking at about
  1 m, including walking alone. Add a stationary 1 m set with consenting
  background conversation. Keep each condition's background samples separate.

Accepted audio, annotations, timings and private reports remain in
`~/Library/Application Support/denise-vr/benchmarks/.acoustic/SESSION/`
until you delete the session directory. Use Finder's Go to Folder to visit that
path. Review the session name before moving its folder to Trash. Empty Trash
when ready to remove it. Keep the files out of Git.

## Motor noise pilot

Use the Studio with the prepared Silero model and the shared connection above.
Record noise alone on the same surface in the same room. Get consent from
everyone audible. The required speaker label is a pseudonym. Leave distance
unset because nobody is speaking. Only the owner controls Denise, separately.
If you need to concentrate on Denise, ask someone else to operate the Studio
or stop the session.

Run one command at a time. Begin with Denise standing still.

```sh
uv run --offline --extra silero denise-vr acoustic record motor-still-01 \
  --target denise --shared --buffer-profile short --detector silero \
  --speaker owner --background quiet --motion stationary
```

Press **n** and Enter to start 15 seconds of noise. After capture, press
**a** and Enter to save, or Enter alone to discard. Repeat for a second
accepted take, then **q** and Enter at the next prompt. Ignore the speech
prompts. Discard accidental speech. After an interruption, repeat the same
command to resume with earlier accepted takes intact.

Repeat at a typical slow walking pace, then a fast one. **Include natural
turns and brief slowdowns** in both. The motion option only labels the audio.

```sh
uv run --offline --extra silero denise-vr acoustic record motor-slow-01 \
  --target denise --shared --buffer-profile short --detector silero \
  --speaker owner --background quiet --motion walking
```

```sh
uv run --offline --extra silero denise-vr acoustic record motor-fast-01 \
  --target denise --shared --buffer-profile short --detector silero \
  --speaker owner --background quiet --motion walking
```

Aim for six takes totaling 90 seconds. Note room, surface and any start or
end offsets from **Receiving** if walking covers only part of a take. Keep
turns inside that interval. Use a separate session for uncertain pace and
label it `unknown` during analysis. Keep the original four `walking-1m` takes
as a separate 60-second reference with unknown pace.

### Compare motor noise offline

Run this on the Mac that has the private sessions. No model, network,
microphone or SSH session is needed. Start with just the original minute
or any subset of the sessions you have. Each source supplies a label and
the exact session name. Supply each session once.

```sh
uv run --offline denise-vr acoustic noise-profile --source unknown walking-1m
```

For the full pilot and reference, run

```sh
uv run --offline denise-vr acoustic noise-profile \
  --source stationary motor-still-01 --source slow motor-slow-01 \
  --source fast motor-fast-01 --source unknown walking-1m
```

The command includes every accepted noise take in each selected session.
It ignores prompted speech. Use `stationary` with stationary sessions and
`slow`, `fast` or `unknown` with walking sessions. Each background has its
own groups. Unknown pace never contributes to the three pilot targets.
Compare typical slow and fast walking with each other and with the stationary
baseline. A difference can reflect a combination of pace, turns and surface.

If the first fast take contained walking only from second 2 to second 9,
append `--interval motor-fast-01 noise-1 2 9` to the full command. This selects
seven seconds including any turns. Times are relative to the first sample,
rounded to the nearest 48 kHz sample, with the end excluded. Use one interval
per take at most. Omit the flag to select whole takes.

Each successful run saves a new owner-only `noise-profile-*.json` index in
the alphabetically first selected session under
`~/Library/Application Support/denise-vr/benchmarks/.acoustic/`. It references
the originals by session, take, checksum and sample offsets. No audio is copied.
Keep the index and referenced sessions private. Removing an index leaves
the recordings intact. Deleting a source session prevents repeat analysis
and also removes any indexes stored there.

To repeat on the other Mac, privately copy the selected session directories
with their original names, WAVs, manifests and any marks to the same location
under your home folder. Preserve owner-only permissions (700 for session
directories and 600 for files). Run with matching labels and ranges.
Compare selection SHA-256 values and analysis versions. Source order and
home directory do not affect the fingerprint. Adding accepted noise takes
changes the selection. Share aggregate results only.

### Reading the motor noise measurements

Levels in dBFS, full-scale samples and arrival gaps over 100 ms refer to
the raw 48 kHz stream. The private report keeps whole-take and selected
measurements separately. A digitally silent take counts toward recorded
duration but contributes no usable seconds. Check quality flags even for a
group with two takes and 30 seconds of usable audio.

Version 1 measures frequency bands after the same 16 kHz conversion used
for Whisper. Each complete second gets a Welch spectrum with a 4,096-sample
Hann window and 50% overlap. The six bands start at 0, 150, 300, 1,000,
3,000 and 6,000 Hz. Each includes its lower edge. The final band includes
8,000 Hz. Reports store power fractions and the console shows percentages.
Each second with spectral power has equal weight. Zero-power seconds and
trailing samples are counted separately. This includes quiet periods below
the earlier exploratory −65 dBFS cutoff, so results can differ from that study.

Rhythm measures how often the sound level rises and falls. Every second,
the analysis examines a four-second window within one selected interval.
It uses 10 ms RMS levels in dBFS with a −120 dBFS floor, removes linear
drift and finds the strongest peak between 0.8 and 10 Hz with a Hann window.
Reports include the median and range of those peaks and the window count.
Silent, constant or short sections can have no estimate. The nominal resolution
is 0.25 Hz even when interpolation produces more digits. Overlapping windows
share samples. A peak can reflect alternating sounds, a harmonic or random
variation. Only the owner's labels establish the pace. Noise alone cannot
establish command recognition quality.

## Mark speech offline

```sh
uv run --offline denise-vr acoustic mark still-1m
uv run --offline denise-vr acoustic mark still-1m --prompt fr-01
```

Each text waveform has one character per 100 ms with seconds labelled above it.
Use the private WAV if needed to identify the target voice in noise. Enter the
speech start and end in seconds, for example `1.2 2.7`. Press Enter to skip
or keep a mark and **q** to finish. Repeating this step corrects annotations
without editing the WAV. Leave ambiguous intervals unmarked.

## Compare the two paths offline

```sh
uv run --offline denise-vr acoustic replay still-1m
uv run --offline denise-vr acoustic replay still-1m --threshold 0.01
```

Run from the repository with the same pinned FP16 Turbo files. No microphone,
robot or network is needed. Each run verifies the recordings and writes a new
private JSON report alongside the session. It prints aggregates. The report
itself includes transcripts, so keep it private.

Replay uses the saved detector and settings unless explicitly overridden. The second
command compares the older gate against the same unmodified WAVs. The report
distinguishes the replay threshold from the capture threshold. Receiver
timings always describe the original live run. Earlier recordings without
a buffer profile used the default. To resume one, supply its original
threshold to the recorder. Older sessions without detector metadata use RMS.
When overriding a Silero session with `--detector rms`, the default threshold
is 0.0005. Marking needs neither Silero nor Whisper.

Use **marked** results to judge Whisper given the speech interval. Compare
**automatic** results on the same annotated prompts to see what the selected
detector loses. RMS uses the selected threshold, 200 ms of pre-roll, a 600 ms
pause and a 10 s cap. A detection that overlaps the annotation contributes its
text once. Several overlapping fragments are joined in time order. A missing
phrase counts as an empty result. A phrase still open at take end is counted
as unfinished. Unmarked takes contribute signal and detector diagnostics only.

- Compare the same speaker and prompt IDs at 1 m stationary and walking first.
  Check coverage, room, floor and distance before attributing a difference to
  walking. Treat partial sets as pilots. Keep the Mac recordings as context.
- Compare per-language word error rate (WER), exact command hits and the same
  three approved French equivalents used by `benchmark repeat`. WER includes
  conversation. A rise in automatic misses with stable marked accuracy points
  to phrase detection. Poor marked accuracy warrants inspecting the audio first.
- Check false triggers and nonempty outputs per minute of noise separately.
  Check clipping, gaps and the noise spectrum in each private report. Welch
  power density is recorded per frequency bin from zero to 24 kHz. SNR is an
  estimate using the marked interval's mean square minus the duration-weighted
  mean noise power for this session, divided by that noise power, in dB.
  Missing background, clipping or an invalid power ratio makes SNR unavailable.
- Receiver latency starts when the final marked speech block reaches the Studio
  and ends at the last overlapping live result. It includes endpoint detection,
  queuing and decoding. Offline timings separate detection per whole take from
  decoder time per marked interval or automatic phrase. They can include
  first-call warm-up. A source timestamp is unavailable, so neither
  measures full acoustic end-to-end time. Compare median and p95 with counts.
- Leave out any interrupted or dropped take and repeat it. Only accepted
  recordings can appear in reports. Share aggregate results only.

## Compare RMS and Silero at 1 m

For the walking-only baseline, replay the same four unmodified 15 s takes.
Keep the full-scale transient in take 2. Check for 60 s of noise in each
summary and identical dataset SHA-256 values. Count unfinished takes, capped
phrases, triggers and nonempty outputs. This session has no speech to score.

```sh
uv run --offline denise-vr acoustic replay walking-1m --detector rms
uv run --offline --extra silero denise-vr acoustic replay walking-1m --detector silero
```

The first MacBook replay of this minute reproduced four capped phrases,
four false transcripts and four unfinished tails with RMS at 0.0005.
Silero produced zero of each. Both runs included the same full-scale sample
and had zero delivery gaps. These results cover walking noise only.

Leave at least a second of quiet after a command. In a separate check of
66 manually stopped Mac microphone clips, 55 ended with speech still open.
Their final below-release periods lasted only 96–576 ms. Silero needs 19
complete quiet frames (608 ms) to finish a phrase in this configuration.

For speech, use the same consenting speaker, room, floor, orientation and
1 m distance. Start with Denise standing still. In a separate owner-led
session, repeat the 22 prompts during walking, with the owner controlling
Denise independently. Keep the short buffer and collect matching noise in
each condition. Use fresh names to keep these separate from walking-only data.

```sh
uv run --offline --extra silero denise-vr acoustic record still-1m-silero --detector silero --target denise --shared --buffer-profile short --speaker owner --motion stationary --background quiet --distance 1
uv run --offline --extra silero denise-vr acoustic record walk-1m-silero --detector silero --target denise --shared --buffer-profile short --speaker owner --motion walking --background quiet --distance 1
```

Mark speech by ear independently of both detectors. Run this sequence for
each session by changing the first line. Keep annotations fixed between replays.

```sh
session=still-1m-silero
uv run --offline denise-vr acoustic mark "$session"
uv run --offline denise-vr acoustic replay "$session" --detector rms
uv run --offline --extra silero denise-vr acoustic replay "$session" --detector silero
```

Within each matching fingerprint, compare the same annotated prompt IDs.
For each language, count commands gained and lost on exact and equivalent
matches, misses, fragmented prompts and WER. Review missing annotations,
unfinished takes and gaps separately. A quieter detector can also miss speech.

For actual Studio latency, reuse matched live RMS recordings if available or
repeat the two recording commands with `--detector rms` and new names ending
in `-rms`. Mark and replay those sessions too. Compare receiver median, p95
and sample counts across live capture detectors for each motion condition.
Both replays of one session share the original receiver measurements.
Keep RMS as the default pending review of both speech and noise results.

## Synthetic motor noise benchmark

This offline experiment mixes private Mac speech clips with recordings from
Denise in memory. It tests the effect of a single filter on recognition.
Real speech through Denise's microphone is a separate test. Room acoustics,
microphone response and vibration during speech can differ.

Version 1 uses each complete speech clip at −60 dBFS RMS including pauses.
This is an experimental level and carries no distance calibration. Use two
accepted noise takes per condition with a common background. Include turns
in slow and fast walking. Keep unknown pace out of this comparison. The
analysis keeps noise at its original level, discards the first three seconds
before resampling and uses a deterministic excerpt with one second of noise
on either side of the utterance. Both languages use both takes. Each prompt
uses matching offsets across all three conditions and seeds. Excerpts can
overlap. Six source takes remain six independent recordings at most.

The private report records speech gain, source checksums, sample offsets
on the 16 kHz clock, achieved SNR over the embedded clip and the mixture
checksum. Compare selection fingerprints before comparing experiments.
Invalid or clipped mixtures stop the run. Delivery gaps are retained as
warnings. They cannot establish source timing or packet loss.

Only the mixture enters the filter. Silero sees the unfiltered stream
in 512-sample frames at 16 kHz. Five consecutive probabilities below 0.20
allow updates. Speech, uncertainty and partial frames freeze adaptation.
A 512-sample Hann transform with a 256-sample hop updates only when all
overlapping detector frames qualify. The first five eligible spectra initialize
the estimate, followed by an exponential average with a 0.5-second time
constant. Power subtraction with smoothing limits amplitude gains to 0.5–1.
Each mixture starts fresh. The private report records update counts and
filter time including Silero. If initialization never finishes, both decoder
inputs remain identical. Both use the entire mixture, including pauses.

Prepare the pinned FP16 Turbo files from README.md and the optional Silero
installation above. From the repository root on either Mac with all private
inputs, run a single-session check first.

```sh
uv run --offline --extra silero denise-vr benchmark suppression \
  --speech owner-01 --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

Check for 22 clips, 66 mixtures and 330 pairs. Review SNR, inactive filters
and delivery gaps in the private results. Then run the full experiment.

```sh
uv run --offline --extra silero denise-vr benchmark suppression \
  --speech owner-01 --speech owner-02 --speech owner-03 \
  --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

The full run has 66 unique utterances, 198 mixtures and 990 pairs of
Turbo calls. The original and filtered inputs use matching seeds 42–46 in
alternating order. The initial warm-up is excluded. The five repeats test
decoder variation on the same examples. They add no independent recordings.
Review retries to see whether temperature sampling occurred.

A new owner-only `suppression-*.json` in the alphabetically first speech
session contains private transcripts, source references, trial details and
per-session results. Keep it outside Git. It remains until deleted. The
console prints aggregates. Ctrl-C stops the run without publishing partial
scores. A gain or loss counts a matched command trial that changed outcome.
The private report also counts distinct affected clips. Inspect French and
English separately, including lost commands on stationary audio. WER covers
all prompts. Seed SD is the sample standard deviation in percentage points.
Median and p95 filter times measure one complete mixture including Silero.
Decoder times are separate. Neither measures live response delay.

## RNNoise benchmark on the Studio

### One-time RNNoise setup

Run from the project root on each Apple silicon Mac that will run RNNoise.
Install Apple's Command Line Tools if needed (`xcode-select --install`).
Prepare local FP16 Turbo as described in README.md. Keep any optional
Silero installation when syncing the project.

```sh
uv sync --locked --inexact
uv run --no-sync scripts/prepare_rnnoise.py
```

Only setup needs network access. It downloads [Xiph RNNoise at revision
70f1d25](https://github.com/xiph/rnnoise/tree/70f1d256acd4b34a572f999a05c87bf00b67730d)
and the [matching pretrained model archive](https://media.xiph.org/rnnoise/models/rnnoise_data-0a8755f8e2d834eff6a54714ecc7d75f9932e845df35f8b59bc52a7cfe6e8b37.tar.gz).
It checks both SHA-256 pins in `src/denise_vr/benchmark/rnnoise.py`, then
compiles the standard model into `models/rnnoise/librnnoise.dylib` with
Clang. The adjacent `build.json` records the local binary checksum and
source pins. Build locally on the Studio. Keep these files outside Git.
Rerun setup to replace a missing or mismatched build. Other commands
do not require RNNoise.

Check the native build with
`uv run --offline --no-sync pytest -q tests/test_rnnoise.py -k native_delay`.
Expect one pass. A skip means the library is absent. The standard model
has a measured two-frame delay (960 samples or 20 ms at 48 kHz). The test
checks impulses at the beginning, middle and end. The benchmark pads
partial frames, flushes two zero frames, compensates that delay and trims
before returning to 16 kHz. This preserves the whole decoder interval.

### Run the pilot, then the full comparison

Use the Studio for both runs. No SSH, microphone, Silero or live listener
is needed. Use the same private benchmark root under
`~/Library/Application Support/denise-vr/benchmarks/` with speech sessions
directly inside it and the three motor sessions under `.acoustic/`.
Both commands use the [version 1 mixtures](#synthetic-motor-noise-benchmark).

```sh
uv run --offline --no-sync denise-vr benchmark rnnoise \
  --speech owner-01 \
  --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

Check for selection prefix `d691e0855dca` with the current recordings,
22 clips, 66 mixtures, 330 matched triples and 990 decodes. Check the
reported SNR ranges, processing times and stationary losses. If the
fingerprint differs, check the recordings and lockfile before comparing
with prior runs. After verifying the pilot, run all three sessions.

```sh
uv run --offline --no-sync denise-vr benchmark rnnoise \
  --speech owner-01 --speech owner-02 --speech owner-03 \
  --stationary motor-still-01 --slow motor-slow-01 --fast motor-fast-01
```

Expect selection prefix `64ec226ae7f2`, 66 clips, 198 mixtures, 990 matched
triples and 2,970 decodes. Each run includes a separate warm-up. Turbo
uses automatic language detection. Seeds 42–46 repeat each mixture and
rotate the order of the three inputs. Every input reaches Turbo, including
quiet windows. The number of independent recordings is unchanged.

### Read the results

- `raw_to_rnnoise` measures the total effect relative to the original
  16 kHz mixture. `raw_to_converted` isolates the 16 → 48 → 16 kHz round
  trip. `converted_to_rnnoise` measures the additional effect of suppression.
  Upsampling cannot recover the original high frequencies.
- Review exact and equivalent gains and losses by pace and language.
  Counts include repeats. Use distinct affected clip counts in the private
  report to spot repeated losses. WER includes conversation. A stationary
  warning can reflect any command loss, more empty outputs or worse mean
  WER, even within a single session.
- Conversion time includes one shared upsampling and both downsamplings.
  RNNoise time includes state creation, padding, processing and flushing.
  Both are measured once per mixture. Decoder times are per scored call.
  These offline measurements cannot establish live response delay.
- Each completed run adds an owner-only `rnnoise-*.json` file in the first
  speech session alphabetically (`owner-01` here). Use `summary.by_session`
  for breakdowns and `examples` for individual source offsets, levels, hashes,
  retries, transcripts and scores. Keep these files private and outside Git.
  Delete the specific report in Finder when finished. Ctrl-C cancels before
  publication. No intermediate audio is saved.
- Verify any promising result separately on native microphone recordings
  before changing live behavior. No result automatically enables RNNoise.
