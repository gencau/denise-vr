from pathlib import Path

import pytest

from denise_vr.cli import main
from denise_vr.config import Settings, read_settings


def test_defaults_and_example():
    assert read_settings(None) == Settings()
    assert read_settings(Path("denise-vr.example.toml")).model == Settings.model.resolve()


@pytest.mark.parametrize("device,language", [(0, "en"), ("USB mic", "fr"), (3, "auto")])
def test_settings(tmp_path, device, language):
    path = tmp_path / "test.toml"
    path.write_text(f"device = {device!r}\nlanguage = {language!r}\nmodel = 'tiny'\nthreshold = 0.2")
    assert read_settings(path) == Settings(language, tmp_path / "tiny", 0.2, device)


@pytest.mark.parametrize("bad", [
    None, "invalid =", "language = 'fr-CA'", "device = -1", "device = true",
    "device = ''", "threshold = 0", "threshold = nan", "threshold = 1.2",
    "threshold = true", "model = 1", "devise = 4",
])
def test_reject_before_listening(tmp_path, capsys, bad):
    path = tmp_path / "bad.toml"
    if bad is not None:
        path.write_text(bad)
    assert main(["transcribe", "--config", str(path)]) == 1
    output = capsys.readouterr()
    assert not output.out
    assert ("configuration" if bad is None or bad == "invalid =" else bad.split()[0]) in output.err
