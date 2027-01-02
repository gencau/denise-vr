"""Reference training and explanations, independent of the calling application."""
from dataclasses import dataclass

import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from .features import vectorizer

SEED = 17
SETTINGS = dict(solver="lbfgs", max_iter=500, tol=1e-9, random_state=SEED)


def split(rows, held_out=None):
    """Partitions are declared before fitting, including related expressions."""
    parts = {"train": [], "validation": [], "test": []}
    seen = {}
    for row in rows:
        key = row.partition
        if held_out and (row.intent == held_out) != (key == "test"):
            continue
        for field in ("group", "speaker", "session"):
            value = getattr(row, field)
            if value and seen.setdefault((field, value), key) != key:
                raise ValueError("related examples cross partitions")
        parts[key].append(row)
    if not all(parts.values()):
        raise ValueError("empty partition")
    return parts["train"], parts["validation"], parts["test"]


@dataclass
class Reference:
    mode: str
    features: TfidfVectorizer
    model: LogisticRegression

    def explain(self, hit):
        vector = self.features.transform([hit]).tocsr()
        if not vector.nnz:
            return None
        vector.sort_indices()
        weights = self.model.coef_[0, vector.indices]
        return {
            "indices": vector.indices.tolist(),
            "values": vector.data.tolist(),
            "contributions": (weights * vector.data).tolist(),
            "linear": float(self.model.decision_function(vector)[0]),
            "score": float(self.model.predict_proba(vector)[0, 1]),
        }

    def predict(self, hits):
        if not hits:
            return []
        x = self.features.transform(hits).tocsr()
        return [float(p) if n else None
                for p, n in zip(self.model.predict_proba(x)[:, 1], np.diff(x.indptr))]


def fit(train, mode, *, weights=None):
    if any(row.partition != "train" for row in train):
        raise ValueError("fitting requires training rows only")
    usable = [r for r in train if r.hit is not None]
    features = vectorizer(mode)
    x = features.fit_transform([r.hit for r in usable])
    sample_weight = weights(usable) if weights else None
    model = LogisticRegression(**SETTINGS).fit(
        x, [int(r.requested) for r in usable], sample_weight=sample_weight
    )
    return Reference(mode, features, model)


def metadata():
    return {"sklearn": sklearn.__version__, "numpy": np.__version__,
            "labels": {"0": "negative", "1": "requested"}, "settings": SETTINGS}
