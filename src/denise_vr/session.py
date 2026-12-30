import sys
from threading import Thread

from .audio import Capture, at_16khz, microphone
from .config import Settings
from .recognition import prepare


def listen(settings: Settings):
    print("Loading local Whisper model…", file=sys.stderr)
    decode = prepare(settings)
    capture = Capture(settings.threshold)
    with microphone(settings.device) as (stream, rate):
        reader = Thread(target=capture.read_stream, args=(stream, rate), name="microphone")
        reader.start()
        try:
            while True:
                samples = at_16khz(capture.next_phrase(), rate)
                text = decode(samples).strip()
                if text:
                    print(text, flush=True)
        finally:
            capture.stop.set()
            reader.join(timeout=0.25)
            if reader.is_alive():
                # A stalled device may leave a blocking read outstanding.
                stream.abort()
                reader.join()
