import csv
import json
from pathlib import Path
import tempfile
import unittest

from datapulse.analytics import ADDITIVE, Filters, basis_points, export_report, month_range, report
from datapulse.database import connect, import_dataset
from datapulse.dataset import PRODUCTS, STORES, read_verified, summarize


class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.db = cls.root / "example.sqlite"
        import_dataset("data/example", cls.db)
        cls.sales, cls.manifest = read_verified("data/example")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_all_totals_and_every_breakdown_reconcile(self):
        r = report(self.db)
        self.assertTrue(r["synthetic_only"])
        self.assertEqual({k:r["kpis"][k] for k in ADDITIVE}, self.manifest["summary"])
        self.assertEqual(len(r["monthly"]), 24)
        self.assertEqual(r["monthly"][0]["month"], "2024-01")
        self.assertEqual(r["monthly"][-1]["month"], "2025-12")
        for group in [r["monthly"], *r["breakdowns"].values()]:
            for k in ADDITIVE:
                self.assertEqual(sum(x[k] for x in group), r["kpis"][k])

    def test_combined_filters_and_independent_accounting(self):
        f = Filters(start="2024-02-01", end="2025-06-30", region="North", category="Home", channel="online")
        r = report(self.db, f)
        expected = [s for s in self.sales if f.start <= s.sold_on <= f.end
                    and STORES[s.store_id] == f.region and PRODUCTS[s.product_id][0] == f.category
                    and s.channel == f.channel]
        self.assertEqual({k:r["kpis"][k] for k in ADDITIVE}, summarize(expected))
        self.assertEqual(len(r["monthly"]), 17)
        self.assertEqual({x["value"] for x in r["breakdowns"]["region"]}, {"North"} if expected else set())

    def test_no_match_zero_fill_and_undefined_rates(self):
        f = Filters(start="2024-02-01", end="2024-04-30", store_id="S01", region="South")
        r = report(self.db, f)
        self.assertEqual(len(r["monthly"]), 3)
        for x in [r["kpis"], *r["monthly"]]:
            self.assertTrue(all(x[k] == 0 for k in ADDITIVE))
            self.assertIsNone(x["return_rate_bps"])
            self.assertIsNone(x["gross_margin_bps"])
        self.assertTrue(all(not group for group in r["breakdowns"].values()))

    def test_inclusive_single_day(self):
        day = self.sales[0].sold_on
        r = report(self.db, Filters(start=day, end=day))
        self.assertEqual(len(r["monthly"]), 1)
        self.assertEqual(r["kpis"]["sales_lines"], sum(s.sold_on == day for s in self.sales))

    def test_validation_and_injection(self):
        for change in ({"start":"2024-02-30"}, {"start":"20240101"}, {"end":"2026-01-01"},
                       {"start":"2025-01-01","end":"2024-01-01"}, {"store_id":"X"},
                       {"channel":"' OR 1=1 --"}, {"product_id":True}, {"category":"unknown"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Filters(**change)
        self.assertEqual(report(self.db)["kpis"]["sales_lines"], 120)

    def test_basis_point_rounding(self):
        self.assertEqual(basis_points(1, 3), 3333)
        self.assertEqual(basis_points(1, 32), 313)
        self.assertEqual(basis_points(-1, 32), -313)
        self.assertIsNone(basis_points(0, 0))

    def test_month_range_inclusive(self):
        self.assertEqual(list(month_range("2024-12-31","2025-02-01")), ["2024-12","2025-01","2025-02"])

    def test_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = report(self.db, Filters(start="2025-01-01", end="2025-02-28"))
            out = Path(tmp) / "report"
            export_report(result, out)
            self.assertEqual(json.loads((out / "report.json").read_text()), result)
            with (out / "monthly.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 2)
            self.assertEqual(sum(int(x["net_revenue_cents"]) for x in rows), result["kpis"]["net_revenue_cents"])
            with self.assertRaises(FileExistsError):
                export_report(result, out)

    def test_view_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "tamper.sqlite"
            import_dataset("data/example", db)
            c = connect(db)
            try:
                original = c.execute("SELECT sql FROM sqlite_schema WHERE name='sales_line_metrics'").fetchone()[0]
                c.execute("DROP VIEW sales_line_metrics")
                # Swap the view's regional label while preserving total sums.
                c.execute(original.replace("s.region,", "'North' AS region,"))
                with self.assertRaisesRegex(ValueError, "region breakdown"):
                    report(db)
            finally:
                c.close()
