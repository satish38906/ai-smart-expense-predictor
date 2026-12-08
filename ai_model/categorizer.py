"""Smart expense categorisation (TF-IDF character n-grams + Logistic Regression).

Character n-grams make the model tolerant to typos and brand names it has not
seen verbatim ("swiggi", "dominoes"). User-confirmed rows (manual choice or
manual correction) are mixed into the training data with a higher weight, so
the classifier learns each user's own vocabulary.
"""
from __future__ import annotations

import re
from typing import Iterable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from .train_data import TRAINING_PHRASES

USER_SAMPLE_WEIGHT = 3.0
MIN_CONFIDENCE = 0.30


def _clean(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


class ExpenseCategorizer:
    def __init__(self, user_samples: Iterable[tuple[str, str]] | None = None):
        texts, labels, weights = [], [], []
        for category, phrases in TRAINING_PHRASES.items():
            for phrase in phrases:
                texts.append(_clean(phrase))
                labels.append(category)
                weights.append(1.0)
        for description, category in (user_samples or []):
            cleaned = _clean(description)
            if cleaned and category:
                texts.append(cleaned)
                labels.append(category)
                weights.append(USER_SAMPLE_WEIGHT)

        self.vectorizer = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True
        )
        features = self.vectorizer.fit_transform(texts)
        self.model = LogisticRegression(C=12.0, max_iter=2000)
        self.model.fit(features, labels, sample_weight=np.array(weights))
        self.classes = list(self.model.classes_)

    def predict(self, description: str, allowed: Iterable[str] | None = None) -> dict:
        """Return the best category plus the top alternatives.

        `allowed` restricts the answer to categories the user can actually use.
        If confidence is too low the result falls back to "Other".
        """
        cleaned = _clean(description)
        if not cleaned:
            return {"category": "Other", "confidence": 0.0, "alternatives": []}

        probs = self.model.predict_proba(self.vectorizer.transform([cleaned]))[0]
        ranked = sorted(zip(self.classes, probs), key=lambda p: p[1], reverse=True)
        if allowed is not None:
            allowed_set = {a.lower() for a in allowed}
            ranked = [r for r in ranked if r[0].lower() in allowed_set] or ranked

        best, confidence = ranked[0]
        if confidence < MIN_CONFIDENCE:
            best, confidence = "Other", float(confidence)
        return {
            "category": best,
            "confidence": round(float(confidence), 3),
            "alternatives": [
                {"category": c, "confidence": round(float(p), 3)} for c, p in ranked[:3]
            ],
        }
