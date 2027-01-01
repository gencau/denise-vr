# Evaluate onboard wake-word detection

## Why

Today's SSH listener sends about 346 MB of microphone audio per hour to the
Studio, even in an empty room. Detecting “Denise” before transmission could
reduce both traffic and exposure of household conversations, at the risk of
missing commands or clipping the name.

## What Changes

- Simulate the microphone side on a Mac using offline English recordings.
  Compare continuous audio with a two-second rolling buffer and a bounded
  stream that opens only after a local wake detection.
- Verify the audio boundaries with scripted triggers. Separately evaluate
  a lightweight streaming detector for “Denise” if a suitable model is
  available. Identify missing data or model support explicitly.
- Measure audio bytes, false triggers, missed wake words, retained commands,
  latency and host resource use. Keep full transcription on the Studio with
  FP16 Turbo. Report whether further testing is justified.

## Capabilities

### New Capabilities

- `wake-gated-audio` — Offline evaluation of which microphone samples would leave Denise after a wake detection and what the Studio could recognize.

### Modified Capabilities

## Impact

Future work stays in the offline Python acoustic tools, tests and field
guide in `denise-vr`. No change to live SSH capture, the [v1 event format](../../../examples/transcription-v1/README.md)
or the owner's C++17 interpreter. No microphone access, network service,
onboard installation, robot control or firmware changes. Any hardware
trial needs separate review and owner participation.
