from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from ml.train_paysim import make_features

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = PROJECT_ROOT / "models" / "paysim_lgbm.joblib"


class ModelNotReadyError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _load_artifact(model_path: str, modified_time: float):
    try:
        return joblib.load(model_path)
    except Exception as exc:
        raise ModelNotReadyError(f"Could not load the trained PaySim model: {exc}") from exc


def predict_transaction(transaction_type: str, amount: float, step: int) -> dict:
    model_path = Path(os.getenv("TRUSTNET_MODEL_PATH", str(DEFAULT_MODEL))).expanduser().resolve()
    if not model_path.is_file():
        raise ModelNotReadyError(
            "No trained PaySim model was found. Put the CSV in data/raw and run "
            "python -m ml.train_paysim before using this tool."
        )

    try:
        amount_value = float(amount)
        step_value = int(step)
    except (TypeError, ValueError) as exc:
        raise ValueError("Amount must be numeric and step must be an integer.") from exc
    if amount_value <= 0 or amount_value > 1_000_000_000_000:
        raise ValueError("Amount must be greater than zero and within the supported range.")
    if step_value < 1 or step_value > 744:
        raise ValueError("PaySim step must be between 1 and 744 (hourly simulation steps).")

    tx_type = str(transaction_type or "").strip().upper()
    if tx_type not in {"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"}:
        raise ValueError("Choose a supported PaySim transaction type.")

    artifact = _load_artifact(str(model_path), model_path.stat().st_mtime)
    row = pd.DataFrame([{"step": step_value, "type": tx_type, "amount": amount_value}])
    features = make_features(row).reindex(columns=artifact["feature_columns"], fill_value=0)
    score = float(artifact["model"].predict_proba(features)[0, 1])
    threshold = float(artifact["threshold"])
    flagged = score >= threshold
    return {
        "model_score": round(score * 100, 2),
        "decision_threshold": round(threshold * 100, 2),
        "flagged_for_review": bool(flagged),
        "result": "Flag for review" if flagged else "Not flagged by this model",
        "model_name": "TRUSTNET AI · PaySim LightGBM",
        "dataset_scope": "Synthetic PaySim mobile-money transactions",
        "limitations": [
            "The model score is not a calibrated fraud probability.",
            "PaySim is synthetic mobile-money data, not Indian UPI or live bank data.",
            "A model flag is a review signal, not proof of fraud; a non-flag is not proof of safety.",
            "The model evaluates transaction type, amount and simulation time only; it does not assess a UPI ID or phone-number owner.",
        ],
    }
