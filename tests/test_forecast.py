import tempfile
import unittest
from pathlib import Path
from datapulse.database import import_dataset
from datapulse.forecast import fit_forecast, forecast, next_month


def months(values, start="2024-01"):
    result = []
    for value in values:
        result.append((start, value))
        start = next_month(start)
    return result


class ForecastTests(unittest.TestCase):
    def test_constant_and_linear(self):
        self.assertEqual(fit_forecast(months([500]*12), 1)[0],
                         {"month":"2025-01","last_value":500,"seasonal_naive":500,"linear_trend":500})
        result = fit_forecast(months(list(range(100,1300,100))), 3)
        self.assertEqual([r["linear_trend"] for r in result], [1300,1400,1500])
        self.assertEqual([r["seasonal_naive"] for r in result], [100,200,300])
        self.assertEqual([r["last_value"] for r in result], [1200]*3)

    def test_negative_trend_clipped(self):
        result = fit_forecast(months(list(range(1200,0,-100))), 3)
        self.assertEqual([r["linear_trend"] for r in result], [0,0,0])

    def test_validation(self):
        for values in (months([1]*11), months([1]*11 + [-1]), months([1]*11 + [True])):
            with self.assertRaises(ValueError):
                fit_forecast(values)
        for horizon in (0,7,True,1.5):
            with self.assertRaises(ValueError):
                fit_forecast(months([1]*12), horizon)
        history = months([1]*12)
        history[6] = ("2024-08",1)
        with self.assertRaises(ValueError):
            fit_forecast(history)

    def test_verified_cutoff_and_determinism(self):
        with tempfile.TemporaryDirectory() as directory:
            db=Path(directory)/"test.sqlite"
            import_dataset("data/example",db)
            result=forecast(db,"2024-12",6)
            self.assertEqual(result,forecast(db,"2024-12",6))
            self.assertEqual(result["training_months"],12)
            self.assertEqual(result["predictions"][-1]["month"],"2025-06")
            self.assertTrue(result["synthetic_only"])
            with self.assertRaises(ValueError):
                forecast(db,"2024-11",3)
