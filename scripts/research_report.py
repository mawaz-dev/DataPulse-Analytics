"""Render a deterministic, human-readable research report from audited data."""
import argparse
from fractions import Fraction
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datapulse.reporting import snapshot


def money(cents):
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"{sign}${absolute // 100:,}.{absolute % 100:02d}"


def rate(bps):
    return "N/A" if bps is None else f"{bps / 100:.2f}%"


def metric(value):
    return "N/A" if value is None else f"{value:.4f}%"


def render(data):
    """Render only derived, replayable fields; no clock, path or prose claims of causation."""
    analytics = data["analytics"]
    totals = analytics["kpis"]
    forecast, backtest, anomalies = (data[k] for k in ("forecast", "backtest", "anomalies"))
    params = data["parameters"]
    lines = [
        "# DataPulse Analytics — reproducible synthetic retail study", "",
        "## Scope and provenance", "",
        "This study uses exclusively fictional seeded retail records. It is not evidence of real business performance.",
        f"- Source CSV SHA-256: `{data['source_sha256']}`",
        f"- Period: {analytics['filters']['start']} to {analytics['filters']['end']} (inclusive); currency USD.",
        f"- Forecast horizon: {params['horizon']} months; minimum backtest training: {params['min_train']} months.",
        f"- Anomaly history: {params['window']} months; practical floor: {money(params['floor_cents'])}.",
        "", "## Reconciled retail KPIs", "",
        "| Metric | Result |", "| --- | ---: |",
        f"| Sales lines | {totals['sales_lines']:,} |",
        f"| Gross / returned / net units | {totals['gross_units']:,} / {totals['returned_units']:,} / {totals['net_units']:,} |",
        f"| Net revenue | {money(totals['net_revenue_cents'])} |",
        f"| Net cost | {money(totals['net_cost_cents'])} |",
        f"| Gross profit | {money(totals['gross_profit_cents'])} |",
        f"| Return rate | {rate(totals['return_rate_bps'])} |",
        f"| Gross margin | {rate(totals['gross_margin_bps'])} |",
        "", "Monthly totals include all calendar months; zero denominators have no defined rate.", "",
        "| Month | Sales lines | Net revenue | Gross profit |", "| --- | ---: | ---: | ---: |",
    ]
    for row in analytics["monthly"]:
        lines.append(f"| {row['month']} | {row['sales_lines']:,} | {money(row['net_revenue_cents'])} | {money(row['gross_profit_cents'])} |")
    lines += ["", "## Chronological forecast comparison", "",
              f"Final training month: {forecast['training_cutoff']}. All {forecast['training_months']} complete months train the displayed future baselines.",
              f"Rolling-origin evaluation uses {backtest['origins']} expanding training origins; each origin predicts the next {backtest['horizon']} complete months.",
              "Overlapping target months are distinct origin/step observations, not independent samples. WAPE is undefined when total observed revenue is zero.", "",
              "| Baseline | Pooled observations | Total absolute error | MAE (cents) | WAPE |",
              "| --- | ---: | ---: | ---: | ---: |"]
    scores = {}
    for model in forecast["models"]:
        overall = backtest["metrics"][model]["overall"]
        scores[model] = Fraction(overall["absolute_error_cents"], overall["observations"])
        lines.append(f"| {model} | {overall['observations']} | {money(overall['absolute_error_cents'])} | {overall['mae_cents']:.2f} | {metric(overall['wape_percent'])} |")
    best = ", ".join(model for model, score in scores.items() if score == min(scores.values()))
    lines += ["", f"Lowest exact pooled MAE on these fictional folds: **{best}**. This is a retrospective comparison, not a guarantee or an independently validated model-selection result.", "",
              "| Baseline | Step | Observations | MAE (cents) | WAPE |", "| --- | ---: | ---: | ---: | ---: |"]
    for model in forecast["models"]:
        for row in backtest["metrics"][model]["by_step"]:
            lines.append(f"| {model} | {row['step']} | {row['observations']} | {row['mae_cents']:.2f} | {metric(row['wape_percent'])} |")
    lines += ["", "### Future baseline values (no observed outcomes)", "",
              "| Month | " + " | ".join(forecast["models"]) + " |",
              "| --- | " + " | ".join("---:" for _ in forecast["models"]) + " |"]
    for row in forecast["predictions"]:
        lines.append("| " + row["month"] + " | " + " | ".join(money(row[m]) for m in forecast["models"]) + " |")
    lines += ["", "## Past-only anomaly screening", "",
              "Each month is compared with the median of earlier complete months; the threshold is the larger of the practical floor and 4.4478 × MAD. Warmup months are not classified.", "",
              "| Status | Months |", "| --- | ---: |"]
    for status, count in anomalies["counts"].items():
        lines.append(f"| {status} | {count} |")
    lines += ["", "| Month | Observed revenue | Prior baseline (cents) | Threshold (cents) | Status |",
              "| --- | ---: | ---: | ---: | --- |"]
    for row in anomalies["months"]:
        baseline = "N/A" if row["baseline_cents"] is None else f"{row['baseline_cents']:.2f}"
        threshold = "N/A" if row["threshold_cents"] is None else f"{row['threshold_cents']:.4f}"
        lines.append(f"| {row['month']} | {money(row['observed_cents'])} | {baseline} | {threshold} | {row['status']} |")
    lines += ["", "## Limitations", "",
              "- The seeded generator imposes an artificial seasonal pattern; this is a reproducibility demonstration, not real market evidence.",
              "- Baselines omit covariates and uncertainty intervals; small, overlapping validation folds limit interpretation.",
              "- Median/MAD flags are exploratory deviations, not fraud detection or statistical guarantees.",
              "- The source hash identifies exact CSV bytes; regenerate and audit the dataset and replay the bundle rather than trusting a hash alone.",
              "", "See the repository's reporting, forecast, anomaly and dataset guides for definitions and replay instructions.", ""]
    return "\n".join(lines)


def write_report(database, output, **parameters):
    report = render(snapshot(database, **parameters))
    # Compute and validate before opening; do not overwrite prior evidence.
    with Path(output).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database")
    parser.add_argument("output")
    parser.add_argument("--horizon", type=int, default=3)
    parser.add_argument("--min-train", type=int, default=12)
    parser.add_argument("--window", type=int, default=6)
    parser.add_argument("--floor-cents", type=int, default=10000)
    a = parser.parse_args()
    write_report(a.database, a.output, horizon=a.horizon, min_train=a.min_train,
                 window=a.window, floor_cents=a.floor_cents)


if __name__ == "__main__":
    main()
