# Denise microphone field guide

Run these commands on the Studio from the repository root after the README setup.
Only the owner starts a hardware session. The three remote commands are
`acoustic check`, `acoustic listen` and `acoustic record`. Each needs an explicit
trusted SSH target. Local transcription, automated tests and replay never contact Denise.
The application has no discovery, camera, motion, mixer or service-management path.
Only you operate Denise using her usual controls. Stop if her behavior changes.

## Check audio first

Use a trusted SSH alias in place of `denise` throughout. Ask the owner to verify
the host key and arrange noninteractive SSH authentication on the Studio beforehand.
The alias must point to Denise on local Wi-Fi with the correct login and no
forced commands. No automatic host registration or discovery occurs.

```sh
uv run --offline denise-vr acoustic check --target denise
```

After **Receiving**, listen for room noise for two seconds and then speak.
The check requests five seconds of mono PCM16 at 48 kHz over SSH. It stores
nothing. Look for a plausible RMS and peak in dBFS, zero full-scale samples
and few arrival gaps over 100 ms. Repeat in quiet and compare the levels.
Digital silence means bytes arrived but every sample was zero. An empty stream
indicates a capture or transport problem. A delivery gap may reflect buffering.
The raw stream has no source clock or sequence numbers.

## Listen on the Studio

Prepare only the pinned [Turbo weights from the README](README.md#prepare-the-three-local-models)
and config in `models/whisper-large-v3-turbo`. Run from the project root.

```sh
uv run --offline denise-vr acoustic listen --target denise
```

The acoustic commands select FP16 Turbo explicitly. They ignore the local microphone
TOML and never download a model. Wait for **Receiving**, speak French and English,
and leave at least 600 ms between phrases. Transcripts appear on stdout and
diagnostics on stderr. Ctrl-C closes SSH. Check and listen save no audio or text.
Verify that a subsequent check can open and release the microphone.

If SSH fails, verify the alias, Wi-Fi and existing trust and login on the Studio.
Stop on a busy device or a missing `arecord`. The petting detector may already
use the microphone. Do not stop services or change settings. On silence, a stall
or an overrun, inspect the connection and capture conditions before restarting.
Large backlogs drop incoming live phrases and invalidate recording takes.

## Record a condition

Use a new session name for each combination of speaker, motion, background and
distance. Pseudonyms and short background labels avoid personal details.
Get consent from everyone audible, including background speakers. Keep the
room, surface, orientation, speaker and gain as consistent as possible.
Measure from Denise's face. Omit distance if unknown and note deviations in
your field notes. Walking is only a label. If supervising Denise takes your
attention, stop recording or have a second person run the Studio.

```sh
uv run --offline denise-vr acoustic record still-1m --target denise --speaker owner --motion stationary --background quiet --distance 1
```

- Begin with a stationary pilot at 1 m. Press **n** for 15 seconds of room
  noise. With no speech expected, even silent takes can be retained for review.
- Press **Enter** at a prompt to begin eight seconds of capture. Wait for
  **Receiving**, leave a second of background, say the phrase once, then
  stay quiet. Preserve the trailing audio even if detection fails.
- After capture, **a** accepts the take, **Enter** discards it and **q** exits
  without saving that take. Use **q** at the next prompt to pause after the
  first French and English pair. Repeat the command with identical conditions
  to resume. SSH is only open during each take.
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
```

Run from the repository with the same pinned FP16 Turbo files. No microphone,
robot or network is needed. Each run verifies the recordings and writes a new
private JSON report alongside the session. It prints aggregates. The report
itself includes transcripts, so keep it private.

Use **marked** results to judge Whisper given the speech interval. Compare
**automatic** results on the same annotated prompts to see what the baseline
detector loses. It uses a 0.01 RMS threshold, 200 ms of pre-roll, a 600 ms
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
  queuing and decoding. Offline timings measure only decoder calls and can
  include first-call warm-up. A source timestamp is unavailable, so neither
  measures full acoustic end-to-end time. Compare median and p95 with counts.
- Leave out any interrupted or dropped take and repeat it. Only accepted
  recordings can appear in reports. Share aggregate results only.
