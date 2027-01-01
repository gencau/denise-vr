"""Owner-led evaluation of Denise’s microphone."""

THRESHOLD = 0.0005  # Linear RMS on the face microphone, independent of Mac audio.
BUFFER_PROFILES = {
    "default": "",
    "short": " --period-time=20000 --buffer-time=80000",
}
