import pytest
from denise_nlu.verify import compare_row


def test_small_error_cannot_change_decision():
    row = dict(reference=dict(indices=[0], values=[1.], score=.5, linear=0.),
               threshold=.5, above_threshold=True)
    with pytest.raises(ValueError, match="decision"):
        compare_row(row, "test 0 0.4999999999 0:1", "test")
    with pytest.raises(ValueError, match="feature"):
        compare_row(row, "test 0 0.5 1:1", "test")
    with pytest.raises(ValueError, match="numeric"):
        compare_row(row, "test 0 0.5 0:0.9", "test")
