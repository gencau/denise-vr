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
