import numpy as np
from denise_nlu.candidate import Candidate
from denise_nlu.features import feature_names, vectorizer


def test_mask_one_occurrence_and_keep_context():
    hit = Candidate("i don't sit down sit down?", "sit", "sit down", 8, 16)
    names = list(feature_names(hit, "combined"))
    assert "m:i" in names and "m:don't @" in names
    assert names.count("m:@") == 1
    assert "m:@ sit" in names and "m:down ?" in names
    assert names.count("f:sit down") == 2
    literal = Candidate.at_phrase("@ <command> sit", "sit", "sit")
    assert list(feature_names(literal, "masked")) == ["m:command", "m:@", "m:command @"]


def test_tf_idf_and_unknowns():
    sit = Candidate.at_phrase("sit", "sit", "sit")
    other = Candidate.at_phrase("jump", "jump", "jump")
    v = vectorizer("full")
    x = v.fit_transform([sit, Candidate.at_phrase("please sit", "sit", "sit")])
    assert np.allclose(x.multiply(x).sum(axis=1), 1)
    assert v.idf_[v.vocabulary_["f:sit"]] == 1
    assert np.isclose(v.idf_[v.vocabulary_["f:please"]], 1 + np.log(3/2))
    assert v.transform([other]).nnz == 0
    assert v.transform([Candidate.at_phrase("xyz sit", "sit", "sit")]).nnz == 1
