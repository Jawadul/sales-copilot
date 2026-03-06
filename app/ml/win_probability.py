from __future__ import annotations
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sqlalchemy.ext.asyncio import AsyncSession

from app.ml.features import build_deal_features

_FEATURE_NAMES = [
    "stage_ordinal", "amount", "has_close_date", "probability",
    "account_persons_count", "account_signals_count", "account_events_count",
    "account_company_size", "account_has_senior_contact",
]

# Pre-initialized model with synthetic weights
_model = GradientBoostingClassifier(n_estimators=10, max_depth=3)
# Fit on minimal synthetic data to initialize
_X_init = np.array([
    [1, 10000, 1, 0.2, 2, 1, 3, 3, 0],
    [3, 50000, 1, 0.5, 5, 3, 10, 5, 1],
    [5, 100000, 1, 0.8, 8, 5, 20, 6, 1],
    [1, 5000, 0, 0.1, 1, 0, 1, 2, 0],
    [2, 20000, 1, 0.3, 3, 2, 5, 4, 1],
    [0, 30000, 1, 0.1, 4, 1, 8, 5, 0],
])
_y_init = np.array([0, 1, 1, 0, 0, 0])
_model.fit(_X_init, _y_init)


async def predict_win(deal_id: str, db: AsyncSession) -> dict:
    """Predict win probability for a deal."""
    features = await build_deal_features(deal_id, db)
    if not features:
        return {"deal_id": deal_id, "error": "Deal not found"}

    feature_vector = np.array([[features.get(f, 0.0) for f in _FEATURE_NAMES]])
    proba = _model.predict_proba(feature_vector)[0]

    win_prob = round(float(proba[1]), 4)
    risk = "low" if win_prob >= 0.6 else "medium" if win_prob >= 0.3 else "high"

    return {
        "deal_id": deal_id,
        "win_probability": win_prob,
        "risk_level": risk,
        "features": features,
        "model": "gradient_boosting_v1",
    }
