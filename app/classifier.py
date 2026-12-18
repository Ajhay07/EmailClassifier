"""Local, no-API email classifier for Arcellor Controls (valve manufacturer).

Combines a TF-IDF + Linear SVM model (trained on seed + corrected data)
with a keyword rule layer that catches obvious cases (e.g. spam) and
nudges ambiguous predictions.
"""
import os
import re
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import Pipeline

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from data.seed_training_data import SEED_DATA, CATEGORIES

if os.environ.get("VERCEL"):
    MODEL_PATH = "/tmp/classifier.joblib"
else:
    MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "model", "classifier.joblib")

KEYWORD_RULES = {
    "Spam": ["click here", "congratulations", "free trial", "lottery", "unsubscribe",
             "viagra", "work from home", "winner", "act now", "100% free"],
    "Complaint / Warranty Claim": ["warranty", "refund", "damaged", "defective", "leaking",
                                    "disappointed", "complaint", "poor quality", "failed"],
    "Billing & Invoice": ["invoice", "payment", "wire transfer", "w-9", "bank details",
                           "balance", "billing"],
    "Order & Shipping": ["purchase order", " po#", "po#", "tracking", "shipment", "delivery date",
                          "ship", "packing list"],
    "Technical Support": ["torque", "troubleshoot", "installation manual", "cad file", "actuator",
                           "cv value", "datasheet", "specification", "leak at the valve"],
    "Partnership / Vendor / Supplier": ["distributor", "partnership", "supply chain", "supplier",
                                          "distribution rights", "logistics services"],
    "Product Inquiry / Quote Request": ["quote", "quotation", "pricing", "price list", "rfq",
                                          "minimum order quantity", "catalog"],
}


def _build_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, stop_words="english")),
        ("clf", CalibratedClassifierCV(LinearSVC(), cv=3)),
    ])


def train_and_save(extra_examples=None):
    """Train the model from seed data plus any extra (text, category) examples."""
    examples = list(SEED_DATA)
    if extra_examples:
        examples.extend(extra_examples)
    texts = [t for t, _ in examples]
    labels = [c for _, c in examples]
    pipeline = _build_pipeline()
    pipeline.fit(texts, labels)
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    return pipeline


def load_model():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    return train_and_save()


_model = None


def get_model():
    global _model
    if _model is None:
        _model = load_model()
    return _model


def reload_model():
    global _model
    _model = load_model()


def _keyword_scores(text):
    lowered = text.lower()
    scores = {}
    for category, keywords in KEYWORD_RULES.items():
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits:
            scores[category] = hits
    return scores


def classify(subject, body):
    text = f"{subject or ''} {body or ''}".strip()
    if not text:
        return {"category": "Other / General", "confidence": 0.0, "scores": {}}

    model = get_model()
    proba = model.predict_proba([text])[0]
    classes = model.classes_
    ml_scores = dict(zip(classes, proba))

    kw_scores = _keyword_scores(text)

    # Blend: keyword hits add a confidence bump per hit, capped.
    combined = dict(ml_scores)
    for category, hits in kw_scores.items():
        bump = min(0.08 * hits, 0.3)
        combined[category] = combined.get(category, 0.0) + bump

    # Renormalize
    total = sum(combined.values()) or 1.0
    combined = {k: v / total for k, v in combined.items()}

    best_category = max(combined, key=combined.get)
    confidence = combined[best_category]

    return {
        "category": best_category,
        "confidence": round(confidence, 3),
        "scores": {k: round(v, 3) for k, v in sorted(combined.items(), key=lambda kv: -kv[1])},
    }
