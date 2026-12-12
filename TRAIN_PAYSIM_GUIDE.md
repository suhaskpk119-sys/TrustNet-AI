# Train TRUSTNET AI with the Kaggle PaySim dataset

This adds a **transaction-level machine-learning model** to the existing TRUSTNET AI app. It is separate from the UPI-ID / phone / URL historical-reputation checks: PaySim does not contain Indian UPI identifiers or real Indian bank transactions.

## 1. Download and place the CSV

1. Download the Kaggle dataset: <https://www.kaggle.com/datasets/ealaxi/paysim1>.
2. Extract the downloaded ZIP file.
3. Find the CSV whose columns include `step`, `type`, `amount` and `isFraud` (the common Kaggle filename is `PS_20174392719_1491204439457_log.csv`).
4. Copy the CSV into this project folder:

```text
TRUSTNET_AI_3D/
  data/
    raw/
      paysim.csv
```

You can keep the original long filename; use it in the `--data` argument instead.

## 2. Install the ML packages

Open PowerShell in the project root (the folder containing `app.py` and `requirements.txt`). Activate the project's environment, then run:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

This project uses pandas for CSV handling, LightGBM for the classifier, scikit-learn for evaluation, and joblib to save the trained model.

## 3. Train the model

From the project root:

```powershell
python -m ml.train_paysim --data ".\data\raw\paysim.csv"
```

Or specify the downloaded Kaggle filename:

```powershell
python -m ml.train_paysim --data ".\data\raw\PS_20174392719_1491204439457_log.csv"
```

Training may take several minutes on the full dataset. The script reads only the four required columns, makes a chronological train/validation/test split using `step`, trains LightGBM with class weighting and early stopping, chooses a decision threshold on the validation set, then reports metrics on the held-out test period.

Outputs:

```text
models/
  paysim_lgbm.joblib     # trained model + threshold + feature metadata
  paysim_metrics.json    # held-out test metrics and split details
```

## 4. Run TRUSTNET AI

Restart the Flask app after training:

```powershell
python app.py
```

Open <http://127.0.0.1:5000>, sign in, then go to **Before Fraud → Transaction risk assessment**. Enter a transaction type, amount and PaySim simulation step (1–744). This calls the trained model through `/api/predict-transaction`.

## 5. Understand the model output

The interface displays a **model output score** and whether it crossed a threshold selected on the validation period. This score is not a calibrated probability. A flagged transaction is a signal for human review, not proof of fraud; a non-flag is not proof of safety.

The model is trained on synthetic mobile-money transactions. It does not assess a UPI ID, phone-number owner, QR payee identity, or the safety of a real Indian transaction. Do not use it for real financial decisions.

## 6. Important PaySim data handling choices

The starter model uses only:

- `step`
- `type`
- `amount`
- derived `log_amount`, hour-of-day, day index and one-hot transaction-type indicators

It deliberately excludes:

- `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest`: the Kaggle dataset notes that fraud transactions are cancelled, so these balances should not be used for fraud detection.
- `isFlaggedFraud`: a separate rule-based flag already present in the dataset; including it can leak an existing detector's decision into the model.
- `nameOrig`, `nameDest`: raw account IDs can encourage memorisation and do not generalise to unseen accounts.

`step` represents an hourly simulation step over 744 steps (about 30 days). A chronological split is used instead of randomly mixing transaction rows, so the held-out test period is later than the training period.

## 7. Read the evaluation correctly

PaySim is highly imbalanced: legitimate rows greatly outnumber fraud rows. Do not judge the model by accuracy alone. Inspect:

- **PR-AUC / average precision** — useful for rare-positive detection.
- **Precision** — how many flagged transactions were labelled fraud in this synthetic test period.
- **Recall** — how many labelled fraud transactions were found.
- **Confusion matrix** — false positives and false negatives at the selected threshold.

These values are only a test on PaySim's synthetic future time window. They do not establish performance on real UPI, bank, or telecom data.

## 8. Common errors

- **CSV not found:** check that your terminal is in the project root, or pass the full CSV path to `--data`.
- **Missing `isFraud` / `type` / `step` / `amount`:** make sure you selected the original PaySim transaction CSV, not a supplementary file.
- **No model found in the app:** run the training command successfully first, then restart Flask.
- **LightGBM install error:** verify that the active virtual environment uses a supported Python version (use Python 3.13 for this project), upgrade pip, then reinstall `requirements.txt`.
- **Out of memory:** close other applications; if necessary, use a smaller training sample for a demo, but document that its metrics are sample-based and less reliable.

The raw CSV and trained model are excluded from version control by `.gitignore`; keep your dataset locally and do not put it in a public source archive.

## 9. Optional one-command Windows download + training

The repository includes `download_and_train_paysim.ps1`. From the project root in PowerShell, run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\download_and_train_paysim.ps1
```

The script reuses a CSV already present in `data/raw/`; otherwise it downloads the published public copy of the PaySim CSV, checks its SHA-256, installs requirements in `.venv` (Python 3.13), then trains the model. The download is about 494 MB. A Kaggle account can still be used to download the canonical file manually; place it in `data/raw/` and rerun the script. See `PAYSIM_DATA_SOURCE.md` for source and attribution.
