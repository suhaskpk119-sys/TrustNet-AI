# PaySim dataset source and attribution

TRUSTNET AI uses the **Synthetic Financial Datasets For Fraud Detection (PaySim)** dataset distributed on Kaggle by `ealaxi`:

- Canonical Kaggle page: https://www.kaggle.com/datasets/ealaxi/paysim1
- Dataset file: `PS_20174392719_1491204439457_log.csv`
- Expected data size: approximately 494 MB
- Expected row count: 6,362,620
- License reported for the canonical Kaggle dataset: Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0). Review the current Kaggle dataset page and license before redistribution.
- Dataset mirror used by the automated downloader: https://huggingface.co/datasets/vitaliy-sharandin/synthetic-fraud-detection/blob/main/PS_20174392719_1491204439457_log.csv
- Published SHA-256 for that mirror file: `16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b`

The mirror reports the same file name and SHA-256 as its archived data artifact. The automated PowerShell script verifies the checksum before training. If you already have the CSV downloaded directly from Kaggle, place it in `data/raw/` and run the script; it will reuse the local file.

Attribution: Lopez-Rojas, E. A., Elmir, A., & Axelsson, S. (2016), *PaySim: A financial mobile money simulator for fraud detection*, European Modelling and Simulation Symposium.

**Scope note:** PaySim is synthetic mobile-money transaction data. It is not Indian UPI data, it does not contain real Indian UPI IDs or real account holders, and its model output must not be treated as proof of fraud or a calibrated probability.
