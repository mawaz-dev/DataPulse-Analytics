"""Past-only robust monthly revenue screening, not fraud detection."""
from fractions import Fraction
from statistics import median
from datapulse.analytics import report
from datapulse.forecast import series_from_report, validate_series


def robust_median(values):
    return median([Fraction(value) for value in values])


def screen(history, window=6, floor_cents=10000):
    history = tuple(history)
    validate_series(history)
    if type(window) is not int or not 3 <= window <= 12:
        raise ValueError("Window must be 3–12 months")
    if type(floor_cents) is not int or floor_cents < 1:
        raise ValueError("Threshold floor must be positive integer cents")
    results = []
    for index,(month,current) in enumerate(history):
        row = {"month":month, "observed_cents":current}
        if index < window:
            results.append(dict(row, status="insufficient_history", baseline_cents=None,
                                mad_cents=None, threshold_cents=None, deviation_cents=None))
            continue
        previous = [value for _,value in history[index-window:index]]
        baseline = robust_median(previous)
        mad = robust_median([abs(value-baseline) for value in previous])
        # Robust Normal-scale estimate, 3 sigma, with an explicit practical floor.
        threshold = max(Fraction(floor_cents), Fraction(44478,10000)*mad)
        deviation = current-baseline
        status = "high" if deviation>threshold else "low" if deviation < -threshold else "within"
        results.append(dict(row, status=status, baseline_cents=float(baseline),
                            mad_cents=float(mad), threshold_cents=float(round(threshold,4)),
                            deviation_cents=float(deviation)))
    counts = {status: sum(row["status"]==status for row in results)
              for status in ("insufficient_history","high","low","within")}
    return {"window_months":window, "floor_cents":floor_cents, "counts":counts, "months":results}


def anomalies(database, window=6, floor_cents=10000):
    data=report(database)
    return {"schema_version":1,"synthetic_only":True,"source_sha256":data["source_sha256"],
            "metric":"net_revenue_cents", **screen(series_from_report(data),window,floor_cents)}
