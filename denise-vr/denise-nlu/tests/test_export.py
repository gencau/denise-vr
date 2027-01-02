import pytest
from denise_nlu.data import corpus
from denise_nlu.evaluate import experiment
from denise_nlu.export import decode, encode, vectors, MAX_BYTES, VERSION


def test_round_trip():
    ref, run = experiment(corpus(), "combined")
    raw = encode(ref)
    version, mode, bias, features = decode(raw)
    assert (version, mode, bias) == (VERSION, ref.mode, ref.model.intercept_[0])
    assert list(features) == list(ref.features.get_feature_names_out())
    assert list(features.values()) == list(zip(ref.features.idf_, ref.model.coef_[0]))
    assert next(vectors(ref, run["threshold"]))["reference"]["indices"]


def test_corrupt_models():
    source = b"DNLU1\twords1\ttest\tfull\t1\t2\t0\n0\tf:a\t1\t1\n1\tf:b\t1\t0\n"
    decode(source)
    for a, b in [(b"DNLU1", b"DNLU2"), (b"words1", b"words2"), (b"f:b", b"f:a"),
                 (b"\t2\t", b"\t3\t"), (b"\n1\t", b"\n5\t"), (b"f:a", b"m:a"),
                 (b"\t0\n", b"\tnan\n"), (b"\t0\n", b"\t1e309\n")]:
        with pytest.raises(ValueError):
            decode(source.replace(a, b))
    for raw in (b"", source[:-1], b"a" * MAX_BYTES + b"\n"):
        with pytest.raises(ValueError):
            decode(raw)
