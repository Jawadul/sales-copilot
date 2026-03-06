from __future__ import annotations
import numpy as np
from sklearn.linear_model import LogisticRegression
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.features import build_lead_features

# Pre-trained placeholder model with reasonable defaults
# In production, this would be trained on historical conversion data
_FEATURE_NAMES = ["persons_count", "signals_count", "events_count", "company_size", "has_senior_contact"]

_model = LogisticRegression()
# Initialize with synthetic weights that make intuitive sense
_model.classes_ = np.array([0, 1])
_model.coef_ = np.array([[0.1, 0.15, 0.1, 0.2, 0.5]])
_model.intercept_ = np.array([-1.0])


async def score_lead(account_id: str, db: AsyncSession) -> dict:
    """Score a lead's propensity to convert."""
    features = await build_lead_features(account_id, db)
    feature_vector = np.array([[features.get(f, 0.0) for f in _FEATURE_NAMES]])
    proba = _model.predict_proba(feature_vector)[0]

    score = round(float(proba[1]), 4)
    tier = "hot" if score >= 0.7 else "warm" if score >= 0.4 else "cold"

    return {
        "account_id": account_id,
        "score": score,
        "tier": tier,
        "features": features,
        "model": "logistic_regression_v1",
    }
