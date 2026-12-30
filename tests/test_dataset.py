from collections import Counter

import numpy as np
import pytest

from denise_vr.benchmark import dataset

from denise_vr.benchmark.prompts import PROMPTS, VERSION


def test_frozen_prompt_set():
    assert VERSION == 1
    assert len({p.id for p in PROMPTS}) == len(PROMPTS) == 22
    assert [p.language for p in PROMPTS] == ["fr", "en"] * 11
    assert all(p.reference.strip() for p in PROMPTS)
    for language in ("fr", "en"):
        assert Counter(p.category for p in PROMPTS if p.language == language) == {
            "command": 7, "conversation": 4,
        }
    assert "Il fait frette à matin." in {p.reference for p in PROMPTS}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(dataset, "ROOT", tmp_path.resolve() / "benchmarks")
    return dataset.session_dir("owner-01", create=True)


@pytest.mark.parametrize("name", ["../escape", "a/b", ".", "/tmp", "two words", ""])
def test_invalid_session(folder, name):
    with pytest.raises(ValueError, match="simple session"):
        dataset.session_dir(name, create=True)


def test_no_links_or_git(folder):
    (folder.parent / "alias").symlink_to(folder)
    with pytest.raises(ValueError, match="symlinks"):
        dataset.session_dir("alias")
    (folder.parent / ".git").touch()
    with pytest.raises(ValueError, match="outside Git"):
        dataset.session_dir("owner-01")


def test_accept_resume_and_interruption(folder, monkeypatch):
    samples = np.full(1600, 0.1, dtype=np.float32)
    dataset.accept(folder, PROMPTS[0], samples, 16000)
    saved = dataset.read_manifest(folder)
    assert saved["clips"][0]["id"] == "fr-01"
    assert folder.stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in folder.iterdir())
    with pytest.raises(ValueError, match="already recorded"):
        dataset.accept(folder, PROMPTS[0], samples, 16000)

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(dataset.json, "dump", interrupt)
    with pytest.raises(KeyboardInterrupt):
        dataset.accept(folder, PROMPTS[1], samples, 16000)
    assert dataset.read_manifest(folder) == saved
    assert len(list(folder.glob("*.wav"))) == 1
    assert {p.name for p in folder.iterdir()} == {
        ".lock", "manifest.json", saved["clips"][0]["filename"]
    }


def test_prepare_all_clips(complete_set):
    digest, clips = dataset.load_set(complete_set)
    assert len(digest) == 64
    assert len(clips) == len(PROMPTS)
    assert all(c.shape == (1600,) and c.dtype == np.float32 for c in clips)


@pytest.mark.parametrize("failure", ["Duplicate", "Incomplete", "Missing", "changed",
                                     "Invalid WAV", "mono PCM16", "Invalid clip name"])
def test_reject_bad_set(complete_set, failure):
    manifest = dataset.read_manifest(complete_set)
    clips = manifest["clips"]
    first = clips[0]
    path = complete_set / first["filename"]
    if failure == "Duplicate":
        clips[1] = first
    elif failure == "Incomplete":
        clips.pop()
    elif failure == "Missing":
        path.unlink()
    elif failure == "changed":
        path.write_bytes(b"tampered")
    elif failure == "Invalid WAV":
        path.write_bytes(b"invalid")
        first["sha256"] = dataset.hashlib.sha256(path.read_bytes()).hexdigest()
    elif failure == "Invalid clip name":
        first["filename"] = "../escape.wav"
    else:
        first["rate"] = 8000
    dataset.write_json(complete_set / "manifest.json", manifest)
    with pytest.raises(ValueError, match=failure):
        dataset.load_set(complete_set)


def test_model_preflight_offline(tmp_path, monkeypatch, offline):
    from denise_vr.benchmark import models

    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="Missing small"):
        models.check_models()
    model = tmp_path / "models/whisper-small-mlx"
    model.mkdir(parents=True)
    (model / "config.json").write_text('{"n_text_layer":12}')
    (model / "weights.npz").write_bytes(b"truncated")
    with pytest.raises(ValueError, match="Unexpected"):
        models.check_models()
