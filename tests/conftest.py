import socket
import subprocess

import numpy as np
import pytest
import sounddevice

from denise_vr.benchmark import dataset


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Unexpected network, hardware or external process access")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(sounddevice, "InputStream", blocked)
    monkeypatch.setattr(sounddevice, "query_devices", blocked)
    monkeypatch.setattr("denise_vr.audio.check_permission", blocked)
    monkeypatch.setattr(subprocess, "Popen", blocked)


@pytest.fixture
def complete_set(tmp_path, monkeypatch, offline):
    monkeypatch.setattr(dataset, "ROOT", tmp_path.resolve() / "sets")
    folder = dataset.session_dir("test", create=True)
    for i, prompt in enumerate(dataset.PROMPTS, 1):
        samples = np.full(4800, i / 100, dtype=np.float32)
        dataset.accept(folder, prompt, samples, 48000)
    return folder


@pytest.fixture
def make_session(tmp_path, monkeypatch):
    from denise_vr.acoustic import live, storage
    from denise_vr.acoustic.stream import BLOCK, RATE

    N = RATE * storage.NOISE_SECONDS
    monkeypatch.setattr(dataset, "ROOT", tmp_path.resolve() / "sets")

    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected inference or live capture")

    monkeypatch.setattr(live, "turbo", forbidden)
    monkeypatch.setattr(live, "frames", forbidden)
    monkeypatch.setattr("denise_vr.acoustic.silero.Model", forbidden)
    rng = np.random.default_rng(11)

    def make(name="pilot", *, motion="walking", background="quiet", version=2,
             count=1, speech=False, pcm=None, arrivals=None):
        folder = dataset.session_dir(name, create=True, acoustic=True)
        data = dict(version=version, rate=RATE, threshold=0.0005, prompt_version=storage.VERSION,
                    condition=dict(motion=motion, background=background,
                                   distance_m=None, speaker="private-person"),
                    host={}, model=dict(weights_sha256=live.MODELS[live.TURBO][2],
                                        config_sha256=live.CONFIG_SHA256), takes=[])
        if version == 2:
            data.update(detector=storage.RMS(0.0005).info, buffer_profile="short")
        for i in range(count):
            raw = pcm if pcm is not None else rng.integers(-900, 900, N, dtype=np.int16)
            times = arrivals if arrivals is not None else [j / 50 for j in range(N // BLOCK)]
            storage.accept(folder, data, f"noise-{i+1}", raw, times, [])
        if speech:
            raw = np.ones(RATE * storage.SPEECH_SECONDS, np.int16)
            storage.accept(folder, data, "fr-01", raw, [i / 50 for i in range(len(raw) // BLOCK)], [])
        return folder

    return make
