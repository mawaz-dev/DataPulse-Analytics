"""Rolling-origin evaluation; no future observations enter a fitted baseline."""
from fractions import Fraction
from datapulse.analytics import report
from datapulse.forecast import MODELS, fit_forecast, series_from_report, validate_series


def evaluate(history, horizon=3, min_train=12):
    history = tuple(history)
    validate_series(history)
    if type(horizon) is not int or not 1 <= horizon <= 6:
        raise ValueError("Horizon must be 1–6 months")
    if type(min_train) is not int or min_train < 12 or min_train+horizon > len(history):
        raise ValueError("Not enough observations for the requested evaluation")
    folds = []
    for end in range(min_train, len(history)-horizon+1):
        predictions = fit_forecast(history[:end], horizon)
        for step, (pred, (month, actual)) in enumerate(zip(predictions, history[end:end+horizon]), 1):
            if pred["month"] != month:
                raise ValueError("Forecast and observation month mismatch")
            folds.append({"training_cutoff": history[end-1][0], "month": month,
                          "step": step, "actual_cents": actual,
                          "predictions_cents": {model: pred[model] for model in MODELS}})
    def metrics(rows, model):
        errors = [abs(row["predictions_cents"][model]-row["actual_cents"]) for row in rows]
        total = sum(row["actual_cents"] for row in rows)
        return {"observations": len(rows), "absolute_error_cents": sum(errors),
                "mae_cents": float(round(Fraction(sum(errors),len(rows)),2)),
                "wape_percent": float(round(Fraction(100*sum(errors),total),4)) if total else None}
    return {"min_train_months": min_train, "horizon": horizon,
            "origins": len(folds)//horizon, "folds": folds,
            "metrics": {model: {"overall": metrics(folds,model),
                                "by_step": [dict(step=step, **metrics([x for x in folds if x["step"]==step],model))
                                            for step in range(1,horizon+1)]}
                        for model in MODELS}}


def backtest(database, horizon=3, min_train=12):
    data = report(database)
    return {"schema_version":1, "synthetic_only":True, "source_sha256":data["source_sha256"],
            "metric":"net_revenue_cents", **evaluate(series_from_report(data),horizon,min_train)}
