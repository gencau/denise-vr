import json

import pytest

from denise_nlu.evaluate import compare


@pytest.mark.parametrize(("usage", "intent_count"), [(False, 7), (True, 8)])
def test_synthetic_only(tmp_path, monkeypatch, capsys, usage, intent_count):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    probe = tmp_path / "transcript.jsonl"
    probe.write_text("unrelated-private-data")
    report = compare(usage=usage)
    assert report["evidence"] == "synthetic only"
    assert all(len(r["leave_one_out"]) == intent_count for r in report["modes"].values())
    payload = json.dumps(report, allow_nan=False)
    assert "unrelated-private-data" not in payload
    assert '"text":' not in payload and '"vocabulary":' not in payload
    assert capsys.readouterr() == ("", "")
    assert list(tmp_path.iterdir()) == [probe]
