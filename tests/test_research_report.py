from pathlib import Path
import tempfile
import unittest

from datapulse.reporting import snapshot
from scripts.container_start import prepare_demo
from scripts.research_report import money, render, write_report


class ResearchReportTests(unittest.TestCase):
    def test_committed_study_replays_and_matches_exact_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = prepare_demo(tmp)
            data = snapshot(db)
            text = render(data)
            expected = Path("docs/research-study.md").read_text(encoding="utf-8")
            self.assertEqual(text, expected)
            self.assertIn(data["source_sha256"], text)
            self.assertIn(money(data["analytics"]["kpis"]["net_revenue_cents"]), text)
            for row in data["analytics"]["monthly"]:
                self.assertIn(f"| {row['month']} | {row['sales_lines']:,} | {money(row['net_revenue_cents'])}", text)
            for model, metrics in data["backtest"]["metrics"].items():
                self.assertIn(f"| {model} | {metrics['overall']['observations']} |", text)

    def test_report_rejects_overwrite_and_invalid_parameters(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = prepare_demo(tmp)
            result = Path(tmp) / "report.md"
            write_report(db, result, horizon=2, window=4)
            self.assertIn("Forecast horizon: 2 months", result.read_text())
            with self.assertRaises(FileExistsError):
                write_report(db, result)
            invalid = Path(tmp) / "invalid.md"
            with self.assertRaises(ValueError):
                write_report(db, invalid, horizon=7)
            self.assertFalse(invalid.exists())

    def test_ties_and_undefined_wape_are_not_misrepresented(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = snapshot(prepare_demo(tmp))
            for value in data["backtest"]["metrics"].values():
                value["overall"].update(absolute_error_cents=0, mae_cents=0, wape_percent=None)
            text = render(data)
            self.assertIn("**last_value, seasonal_naive, linear_trend**", text)
            self.assertIn("| 0.00 | N/A |", text)
