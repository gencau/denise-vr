def test_training_environment():
    import sys
    from sklearn.linear_model import LogisticRegression

    assert sys.version_info[:2] == (3, 12)
    assert LogisticRegression().fit_intercept
    assert "denise_vr" not in sys.modules
