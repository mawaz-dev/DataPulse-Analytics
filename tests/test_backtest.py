import unittest
from datapulse.backtest import evaluate
from datapulse.forecast import next_month


def series(values):
    m="2024-01"
    history=[]
    for val in values:
        history.append((m,val))
        m=next_month(m)
    return history


class BacktestTests(unittest.TestCase):
    def test_fold_counts_and_constant(self):
        result=evaluate(series([200]*24),3,12)
        self.assertEqual(result["origins"],10)
        self.assertEqual(len(result["folds"]),30)
        for model in result["metrics"].values():
            self.assertEqual(model["overall"]["mae_cents"],0.0)
            self.assertEqual(model["overall"]["wape_percent"],0.0)
            self.assertEqual([m["observations"] for m in model["by_step"]],[10]*3)

    def test_linear_and_seasonal_evaluation(self):
        result=evaluate(series(list(range(100,2500,100))),2)
        self.assertEqual(result["metrics"]["linear_trend"]["overall"]["mae_cents"],0)
        self.assertEqual(result["metrics"]["last_value"]["overall"]["mae_cents"],150)
        self.assertEqual(result["metrics"]["seasonal_naive"]["overall"]["mae_cents"],1200)

    def test_future_mutation_cannot_change_first_predictions(self):
        first=evaluate(series([100]*24),3)["folds"][0]
        changed=evaluate(series([100]*12+[999]*12),3)["folds"][0]
        self.assertEqual(first["predictions_cents"],changed["predictions_cents"])
        self.assertNotEqual(first["actual_cents"],changed["actual_cents"])

    def test_zero_denominator_and_validation(self):
        result=evaluate(series([0]*15),3)
        self.assertIsNone(result["metrics"]["last_value"]["overall"]["wape_percent"])
        for kwargs in ({"min_train":11},{"horizon":7},{"min_train":15},{"horizon":True}):
            with self.assertRaises(ValueError):
                evaluate(series([1]*15),**kwargs)
