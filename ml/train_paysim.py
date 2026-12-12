from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, early_stopping, log_evaluation
from sklearn.metrics import (
    average_precision_score,
    classification_report,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = PROJECT_ROOT / "data" / "raw" / "paysim.csv"
DEFAULT_MODEL = PROJECT_ROOT / "models" / "paysim_lgbm.joblib"
DEFAULT_METRICS = PROJECT_ROOT / "models" / "paysim_metrics.json"
REQUIRED_COLUMNS = {"step", "type", "amount", "isFraud"}
TRANSACTION_TYPES = ["CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"]


def make_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Create inference-safe features; intentionally excludes balance and ID fields."""
    step = pd.to_numeric(frame["step"], errors="coerce").fillna(0).astype("float32")
    amount = pd.to_numeric(frame["amount"], errors="coerce").fillna(0).clip(lower=0).astype("float32")
    tx_type = frame["type"].astype("string").fillna("UNKNOWN").str.upper()

    result = pd.DataFrame(index=frame.index)
    result["step"] = step
    result["amount"] = amount
    result["log_amount"] = np.log1p(amount).astype("float32")
    result["hour_of_day"] = ((step - 1) % 24).astype("float32")
    result["day_index"] = ((step - 1) // 24).astype("float32")
    for value in TRANSACTION_TYPES:
        result[f"type_{value}"] = (tx_type == value).astype("int8")
    result["type_UNKNOWN"] = (~tx_type.isin(TRANSACTION_TYPES)).astype("int8")
    return result.astype("float32")


def choose_threshold(y_true: pd.Series, scores: np.ndarray) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, scores)
    if len(thresholds) == 0:
        return 0.5
    p = precision[:-1]
    r = recall[:-1]
    f1 = 2 * p * r / np.maximum(p + r, 1e-12)
    best = int(np.nanargmax(f1))
    return float(thresholds[best])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Train TRUSTNET AI's PaySim transaction-fraud model."
    )
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to PaySim CSV")
    parser.add_argument("--model-out", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--metrics-out", type=Path, default=DEFAULT_METRICS)
    parser.add_argument("--n-estimators", type=int, default=700)
    parser.add_argument("--n-jobs", type=int, default=-1)
    args = parser.parse_args()

    data_path = args.data.expanduser().resolve()
    if not data_path.is_file():
        print(
            f"ERROR: PaySim CSV not found: {data_path}\n"
            f"Place your downloaded CSV at {DEFAULT_DATA}, or pass --data \"FULL_PATH\".",
            file=sys.stderr,
        )
        return 2

    print(f"Reading PaySim data from: {data_path}")
    # PaySim has millions of rows. Read only the fields used by this model.
    df = pd.read_csv(
        data_path,
        usecols=lambda column: column in REQUIRED_COLUMNS,
        dtype={"step": "int32", "type": "category", "amount": "float32", "isFraud": "int8"},
        low_memory=False,
    )
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        print(f"ERROR: Missing required PaySim columns: {sorted(missing)}", file=sys.stderr)
        return 2

    df = df.dropna(subset=["step", "type", "amount", "isFraud"]).copy()
    df = df[df["isFraud"].isin([0, 1])]
    df = df[df["amount"] >= 0]
    if df.empty or df["isFraud"].nunique() != 2:
        print("ERROR: Dataset must contain both isFraud=0 and isFraud=1 rows.", file=sys.stderr)
        return 2

    steps = np.sort(df["step"].unique())
    if len(steps) < 10:
        print("ERROR: Too few distinct time steps for a chronological split.", file=sys.stderr)
        return 2
    train_end = steps[max(0, int(len(steps) * 0.70) - 1)]
    validation_end = steps[max(1, int(len(steps) * 0.85) - 1)]
    train_df = df[df["step"] <= train_end]
    valid_df = df[(df["step"] > train_end) & (df["step"] <= validation_end)]
    test_df = df[df["step"] > validation_end]

    for name, part in (("train", train_df), ("validation", valid_df), ("test", test_df)):
        if part.empty or part["isFraud"].nunique() != 2:
            print(
                f"ERROR: {name} split does not contain both classes. Check the CSV/time steps.",
                file=sys.stderr,
            )
            return 2

    y_train = train_df["isFraud"].astype("int8")
    y_valid = valid_df["isFraud"].astype("int8")
    y_test = test_df["isFraud"].astype("int8")
    X_train = make_features(train_df)
    X_valid = make_features(valid_df)
    X_test = make_features(test_df)

    print("\nDataset summary")
    print(f"  Rows: {len(df):,}")
    print(f"  Fraud rows: {int(df['isFraud'].sum()):,} ({df['isFraud'].mean() * 100:.4f}%)")
    print(f"  Train: {len(train_df):,} rows through step {train_end}")
    print(f"  Validation: {len(valid_df):,} rows through step {validation_end}")
    print(f"  Test: {len(test_df):,} rows after step {validation_end}")
    print("\nTraining LightGBM. This can take several minutes on the full dataset...")

    model = LGBMClassifier(
        objective="binary",
        n_estimators=args.n_estimators,
        learning_rate=0.04,
        num_leaves=31,
        max_depth=-1,
        min_child_samples=100,
        subsample=0.85,
        colsample_bytree=0.90,
        reg_lambda=1.0,
        class_weight="balanced",
        random_state=42,
        n_jobs=args.n_jobs,
        verbosity=-1,
    )
    model.fit(
        X_train,
        y_train,
        eval_set=[(X_valid, y_valid)],
        eval_metric="auc",
        callbacks=[early_stopping(stopping_rounds=50, verbose=True), log_evaluation(100)],
    )

    valid_scores = model.predict_proba(X_valid)[:, 1]
    threshold = choose_threshold(y_valid, valid_scores)
    test_scores = model.predict_proba(X_test)[:, 1]
    test_predictions = (test_scores >= threshold).astype("int8")

    metrics = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "PaySim synthetic mobile-money transactions (Kaggle)",
        "rows_total": int(len(df)),
        "fraud_rows_total": int(df["isFraud"].sum()),
        "fraud_rate_percent": float(df["isFraud"].mean() * 100),
        "split": {
            "method": "chronological by step; no random row split",
            "train_last_step": int(train_end),
            "validation_last_step": int(validation_end),
            "train_rows": int(len(train_df)),
            "validation_rows": int(len(valid_df)),
            "test_rows": int(len(test_df)),
        },
        "threshold_selected_on_validation_for_f1": float(threshold),
        "best_iteration": int(getattr(model, "best_iteration_", 0) or args.n_estimators),
        "test_average_precision_pr_auc": float(average_precision_score(y_test, test_scores)),
        "test_roc_auc": float(roc_auc_score(y_test, test_scores)),
        "test_confusion_matrix_labels_0_1": confusion_matrix(y_test, test_predictions).tolist(),
        "test_classification_report": classification_report(
            y_test, test_predictions, output_dict=True, zero_division=0
        ),
        "feature_columns": list(X_train.columns),
        "excluded_columns": [
            "nameOrig", "nameDest", "oldbalanceOrg", "newbalanceOrig",
            "oldbalanceDest", "newbalanceDest", "isFlaggedFraud",
        ],
        "important_caveat": (
            "PaySim is synthetic mobile-money data. Its scores are not calibrated probabilities, "
            "not UPI reputation scores, and not validated on Indian real-world transactions."
        ),
    }

    args.model_out.parent.mkdir(parents=True, exist_ok=True)
    args.metrics_out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model": model,
            "threshold": threshold,
            "feature_columns": list(X_train.columns),
            "transaction_types": TRANSACTION_TYPES,
            "metrics": metrics,
        },
        args.model_out,
        compress=3,
    )
    args.metrics_out.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    report = metrics["test_classification_report"]
    print("\n=== HELD-OUT TEST RESULTS ===")
    print(f"PR-AUC (average precision): {metrics['test_average_precision_pr_auc']:.5f}")
    print(f"ROC-AUC: {metrics['test_roc_auc']:.5f}")
    print(f"Validation-selected decision threshold: {threshold:.6f}")
    print(f"Fraud precision: {report['1']['precision']:.4f}")
    print(f"Fraud recall:    {report['1']['recall']:.4f}")
    print(f"Fraud F1-score:  {report['1']['f1-score']:.4f}")
    print(f"Confusion matrix [[TN, FP], [FN, TP]]: {metrics['test_confusion_matrix_labels_0_1']}")
    print(f"\nSaved model:   {args.model_out}")
    print(f"Saved metrics: {args.metrics_out}")
    print("\nTraining complete. The TRUSTNET AI transaction model is ready to load.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
