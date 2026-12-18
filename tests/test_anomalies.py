import unittest
from datapulse.anomalies import screen
from datapulse.forecast import next_month


def series(values):
    month="2024-01"
    result=[]
    for value in values:
        result.append((month,value))
        month=next_month(month)
    return result


class AnomalyTests(unittest.TestCase):
    def test_constant_and_zero_mad(self):
        result=screen(series([10000]*6+[10000,20000,1000]),floor_cents=1000)
        self.assertEqual(result["counts"],{"insufficient_history":6,"high":1,"low":1,"within":1})
        self.assertEqual(result["months"][7]["baseline_cents"],10000)
        self.assertEqual(result["months"][7]["mad_cents"],0)

    def test_threshold_boundary_and_mad(self):
        rows=screen(series([1000,2000,3000,6447,8000]),window=3,floor_cents=10)["months"]
        self.assertEqual(rows[3]["threshold_cents"],4447.8)
        self.assertEqual(rows[3]["status"],"within")
        exact=screen(series([1000]*3+[1100,1101]),window=3,floor_cents=100)["months"]
        self.assertEqual([r["status"] for r in exact[-2:]],["within","high"])

    def test_prefix_invariance(self):
        original=screen(series([10000]*6+[50000]))["months"]
        later=screen(series([10000]*6+[50000,1000000,0]))["months"]
        self.assertEqual(original,later[:7])

    def test_small_series_and_validation(self):
        self.assertEqual(screen(series([0]*2))["counts"]["insufficient_history"],2)
        for kwargs in ({"window":2},{"window":13},{"floor_cents":0},{"floor_cents":True}):
            with self.assertRaises(ValueError):
                screen(series([100]*12),**kwargs)
