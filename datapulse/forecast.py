"""Deterministic monthly revenue baselines on the chronological training prefix."""
from datetime import date
from calendar import monthrange
from fractions import Fraction

from datapulse.analytics import Filters, report
from datapulse.dataset import START, END

MODELS = ("last_value", "seasonal_naive", "linear_trend")


def next_month(month):
    d = date.fromisoformat(month + "-01")
    if month != d.strftime("%Y-%m"):
        raise ValueError("Expected canonical YYYY-MM")
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1).strftime("%Y-%m")


def validate_series(history):
    previous = None
    for month, value in history:
        if type(month) is not str or type(value) is not int or value < 0:
            raise ValueError("Expected chronological month and nonnegative integer cents")
        next_month(month)
        if previous is not None and month != next_month(previous):
            raise ValueError("Series must contain contiguous months")
        previous = month


def fit_forecast(history, horizon=3):
    """Fit only supplied observations. Return future baselines in integer cents."""
    history = tuple(history)
    validate_series(history)
    if type(horizon) is not int or not 1 <= horizon <= 6:
        raise ValueError("Horizon must be 1–6 months")
    if len(history) < 12:
        raise ValueError("At least 12 complete training months are required")
    values = [v for _, v in history]
    n = len(values)
    xs = range(n)
    mean_x = Fraction(n-1, 2)
    mean_y = Fraction(sum(values), n)
    slope = sum((x-mean_x)*(v-mean_y) for x,v in zip(xs,values)) / sum((x-mean_x)**2 for x in xs)
    month = history[-1][0]
    predictions = []
    for step in range(1, horizon+1):
        month = next_month(month)
        trend = mean_y + slope * (n+step-1-mean_x)
        predictions.append({"month": month, "last_value": values[-1],
                            "seasonal_naive": values[-12+step-1],
                            "linear_trend": max(0, round(trend))})
    return predictions


def series_from_report(data):
    return [(r["month"], r["net_revenue_cents"]) for r in data["monthly"]]


def forecast(database, cutoff="2025-06", horizon=3):
    # End-of-month cutoff prevents partial months and never returns later observations.
    next_month(cutoff)
    d = date.fromisoformat(cutoff+"-01")
    end = d.replace(day=monthrange(d.year,d.month)[1]).isoformat()
    data = report(database, Filters(start=START.isoformat(), end=end))
    history = series_from_report(data)
    return {"schema_version": 1, "synthetic_only": True, "source_sha256": data["source_sha256"],
            "metric": "net_revenue_cents", "training_start": history[0][0],
            "training_cutoff": cutoff, "training_months": len(history),
            "horizon": horizon, "models": list(MODELS), "predictions": fit_forecast(history,horizon)}
