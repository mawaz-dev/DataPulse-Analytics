"""Reproducible, independently replayable snapshot of synthetic retail analytics."""
from hashlib import sha256
from pathlib import Path
import shutil

from datapulse.analytics import report
from datapulse.anomalies import screen
from datapulse.backtest import evaluate
from datapulse.dataset import canonical_json
from datapulse.forecast import MODELS, fit_forecast, series_from_report


def snapshot(database, horizon=3, min_train=12, window=6, floor_cents=10000):
    """Derive every panel from one reconciled, complete-period database snapshot."""
    data = report(database)
    history = series_from_report(data)
    return {
        "schema_version": 1, "synthetic_only": True,
        "source_sha256": data["source_sha256"], "currency": data["currency"],
        "parameters": {"horizon": horizon, "min_train": min_train,
                       "window": window, "floor_cents": floor_cents},
        "analytics": data,
        "forecast": {"training_cutoff": history[-1][0], "training_months": len(history),
                     "models": list(MODELS), "predictions": fit_forecast(history, horizon)},
        "backtest": evaluate(history, horizon, min_train),
        "anomalies": screen(history, window, floor_cents),
    }


def bundle_bytes(database, **parameters):
    data = snapshot(database, **parameters)
    payload = canonical_json(data)
    manifest = canonical_json({
        "schema_version": 1, "synthetic_only": True,
        "source_sha256": data["source_sha256"],
        "parameters": data["parameters"],
        "files": {"snapshot.json": {"sha256": sha256(payload).hexdigest(),
                                    "bytes": len(payload)}},
    })
    return {"snapshot.json": payload, "manifest.json": manifest}


def export_bundle(database, output, **parameters):
    files = bundle_bytes(database, **parameters)
    path = Path(output)
    path.mkdir(parents=True, exist_ok=False)
    try:
        # Manifest is written last; a missing manifest means an incomplete export.
        for name, content in files.items():
            (path / name).write_bytes(content)
    except BaseException:
        shutil.rmtree(path)
        raise
    return path


def verify_bundle(database, directory, **parameters):
    """Replay against the audited database, not merely self-reported hashes."""
    path = Path(directory)
    files = bundle_bytes(database, **parameters)
    if {p.name for p in path.iterdir()} != set(files):
        raise ValueError("Unexpected or missing bundle files")
    for name, expected in files.items():
        artifact = path / name
        if artifact.is_symlink() or not artifact.is_file():
            raise ValueError(f"Not a regular bundle file: {name}")
        if artifact.read_bytes() != expected:
            raise ValueError(f"Bundle replay mismatch: {name}")
    return {"verified": True, "source_sha256": snapshot_source(files["manifest.json"])}


def snapshot_source(manifest):
    import json
    return json.loads(manifest)["source_sha256"]
