"""The "chance to buy %" model, trained with scikit-learn on our dataset of 3,000 enquiries.

The columns reason_not_purchased, recovery_action and recovered are never used: they are only known
after the customer decides, so using them would be cheating (data leakage).
"""
import logging

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from . import config, customform

log = logging.getLogger("zappr.ml")
NUMBERS = ["budget_ratio", "product_price", "days_since_enquiry", "delivery_days", "previous_orders",
           "response_time_hours", "customer_interactions", "follow_up_count", "discount_requested",
           "product_available", "delivery_required"]
WORDS = ["business_type", "enquiry_source", "customer_interest"]
LABELS = {
    "budget_ratio": "Budget compared with price", "product_price": "Product price",
    "days_since_enquiry": "Days since enquiry", "delivery_days": "Delivery time",
    "previous_orders": "Past orders", "response_time_hours": "How fast we replied",
    "customer_interactions": "Number of conversations", "follow_up_count": "Number of follow-ups",
    "discount_requested": "Asked for a discount", "product_available": "Product in stock",
    "delivery_required": "Needs delivery", "business_type": "Type of business",
    "enquiry_source": "Where they came from", "customer_interest": "Interest level",
}
VERSION = f"2-{sklearn.__version__}"
_model = None


def _features(table: pd.DataFrame) -> pd.DataFrame:
    table = table.copy()
    table["budget_ratio"] = (table["customer_budget"] / table["product_price"]).clip(0, 3)
    table["product_price"] = np.log1p(table["product_price"].astype(float))
    table["response_time_hours"] = np.log1p(table["response_time_hours"].astype(float))
    return table[NUMBERS + WORDS].astype({column: float for column in NUMBERS})


def _pipeline(classifier):
    return make_pipeline(ColumnTransformer([
        ("numbers", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), NUMBERS),
        ("words", OneHotEncoder(handle_unknown="ignore"), WORDS),
    ]), classifier)


def _contributions(pipeline, features) -> np.ndarray:
    """How much each original column pushes the chance up (+) or down (-), one row per enquiry."""
    steps = pipeline[0]
    matrix = steps.transform(features)
    matrix = np.asarray(matrix.todense()) if hasattr(matrix, "todense") else np.asarray(matrix)
    parts = matrix * pipeline[-1].coef_[0]
    encoder = steps.named_transformers_["words"]
    owners = NUMBERS + [word for word, options in zip(WORDS, encoder.categories_) for _ in options]
    return np.column_stack([parts[:, [o == column for o in owners]].sum(axis=1) for column in NUMBERS + WORDS])


def train() -> dict:
    data = pd.read_csv(config.DATASET)
    features, bought = _features(data), (data["purchase_status"] == "Yes").astype(int)
    train_x, test_x, train_y, test_y = train_test_split(features, bought, test_size=0.25, random_state=42, stratify=bought)

    choices = {
        "Logistic Regression": LogisticRegression(alpha=2, max_iter=2000),
        "Random Forest": RandomForestClassifier(300, min_samples_leaf=8, random_state=42, n_jobs=-1),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=120, max_depth=2, learning_rate=0.08, random_state=42),
    }
    compared = []
    for name, classifier in choices.items():
        chance = _pipeline(classifier).fit(train_x, train_y).predict_proba(test_x)[:, 1]
        guess = chance >= 0.5
        compared.append({"name": name, "auc": round(roc_auc_score(test_y, chance), 3),
                         "accuracy": round(accuracy_score(test_y, guess), 3),
                         "precision": round(precision_score(test_y, guess), 3),
                         "recall": round(recall_score(test_y, guess), 3),
                         "confusion": confusion_matrix(test_y, guess).tolist()})

    # We use Logistic Regression: it scores about the same as the others and can explain every answer.
    final = _pipeline(LogisticRegression(alpha=2, max_iter=2000)).fit(features, bought)
    parts = _contributions(final, features)
    strength = np.abs(parts - parts.mean(axis=0)).mean(axis=0)
    factors = sorted(({"name": LABELS[c], "share": round(float(s / strength.sum()) * 100, 1)}
                      for c, s in zip(NUMBERS + WORDS, strength)), key=lambda f: -f["share"])
    report = {"rows": len(data), "train_rows": len(train_x), "test_rows": len(test_x), "used": "Logistic Regression",
              "baseline": round(float(max(test_y.mean(), 1 - test_y.mean())), 3), "models": compared, "factors": factors}
    model = {"version": VERSION, "pipeline": final, "average": parts.mean(axis=0), "report": report}
    config.MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump(model, config.MODEL_FILE)
    log.warning("Trained the chance-to-buy model: %s", compared[0])
    return model


def get() -> dict:
    """Load the saved model, or train it the first time."""
    global _model
    if _model is None:
        try:
            _model = joblib.load(config.MODEL_FILE)
            if _model["version"] != VERSION:
                _model = None
        except Exception:  # missing, or saved by another version
            _model = None
        _model = _model or train()
    return _model


def predict(leads, business) -> list[dict]:
    """Chance to buy for each lead, with the factors that matter most for that customer."""
    if not leads:
        return []
    today = config.now().date()
    table = pd.DataFrame([{
        "customer_budget": lead.budget if lead.budget is not None else np.nan,
        "product_price": lead.product_price or np.nan,
        "days_since_enquiry": max(0, (today - lead.enquiry_date).days),
        "delivery_days": (lead.product.delivery_days if lead.product else 4) if lead.delivery_required else 0,
        "previous_orders": lead.previous_orders, "response_time_hours": lead.response_hours,
        "customer_interactions": lead.interactions, "follow_up_count": min(lead.follow_up_count, 4),
        "discount_requested": lead.discount_requested,
        "product_available": (lead.product.in_stock and customform.fits(lead.product, customform.wanted(lead, business)[0]) is not False)
                             if lead.product else True,
        "delivery_required": lead.delivery_required, "business_type": business.category,
        "enquiry_source": lead.source, "customer_interest": lead.interest,
    } for lead in leads])
    table[["customer_budget", "product_price", "response_time_hours"]] = (
        table[["customer_budget", "product_price", "response_time_hours"]].astype(float))
    model = get()
    features = _features(table)
    chances = model["pipeline"].predict_proba(features)[:, 1]
    pushes = _contributions(model["pipeline"], features) - model["average"]
    results = []
    for chance, push in zip(chances, pushes):
        top = sorted(zip(NUMBERS + WORDS, push), key=lambda item: -abs(item[1]))[:4]
        results.append({"percent": round(float(chance) * 100),
                        "factors": [{"name": LABELS[c], "helps": bool(p > 0)} for c, p in top if abs(p) > 0.05]})
    return results
