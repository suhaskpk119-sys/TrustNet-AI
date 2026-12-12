import unittest
import pandas as pd

from ml.train_paysim import make_features


class PaySimFeatureTests(unittest.TestCase):
    def test_feature_builder_does_not_use_balance_or_account_identifiers(self):
        frame = pd.DataFrame([{
            "step": 24,
            "type": "TRANSFER",
            "amount": 1250.0,
            "oldbalanceOrg": 8000.0,
            "newbalanceOrig": 6750.0,
            "oldbalanceDest": 100.0,
            "newbalanceDest": 1350.0,
            "nameOrig": "C_SYNTHETIC_1",
            "nameDest": "C_SYNTHETIC_2",
            "isFlaggedFraud": 0,
            "isFraud": 1,
        }])
        features = make_features(frame)
        self.assertIn("amount", features.columns)
        self.assertIn("type_TRANSFER", features.columns)
        self.assertNotIn("oldbalanceOrg", features.columns)
        self.assertNotIn("newbalanceOrig", features.columns)
        self.assertNotIn("nameOrig", features.columns)
        self.assertNotIn("nameDest", features.columns)
        self.assertNotIn("isFlaggedFraud", features.columns)

    def test_unknown_transaction_type_gets_unknown_flag(self):
        frame = pd.DataFrame([{"step": 1, "type": "UNEXPECTED", "amount": 1.0}])
        features = make_features(frame)
        self.assertEqual(int(features.iloc[0]["type_UNKNOWN"]), 1)


if __name__ == "__main__":
    unittest.main()
