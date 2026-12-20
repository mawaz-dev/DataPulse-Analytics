# Reproducible analysis bundles

The bundle combines the full 2024–2025 synthetic retail KPIs, forecast beyond
the final observed month, rolling-origin backtest and past-only anomaly screening.
All panels are derived from one independently reconciled warehouse read; they
share the exact source hash. It deliberately does not use real customer data.

From the repository root, with Python 3.12:

```sh
python -m datapulse import-db data/example --database artifacts/demo.sqlite
python -m datapulse report-bundle artifacts/demo.sqlite artifacts/bundle
python -m datapulse verify-bundle artifacts/demo.sqlite artifacts/bundle
```

Use a fresh output directory. Optional matching arguments for both commands are
`--horizon 1..6`, `--min-train` (at least 12, subject to available history),
`--window 3..12` and positive `--floor-cents`. Defaults are 3, 12, 6 and 10000.

- `snapshot.json`: versioned analytics, baseline forecasts, backtest metrics
  and fold evidence, and anomaly evidence.
- `manifest.json`: exact SHA-256 and byte count, source and parameters.
- Verification reconstructs **both** files from the audited SQLite warehouse;
  rejects changed, missing or extra files and symbolic links. Hashes alone
  cannot establish trusted provenance; use the verified source and replay.

Outputs are deterministic (no wall clock, absolute path or randomness).
Forecasts are demonstration baselines, not financial predictions; anomaly labels
are exploratory signals, not fraud findings. All revenue values are USD cents.

## Browser-to-CLI replay

Launch `python scripts/serve.py artifacts/demo.sqlite` and visit
http://127.0.0.1:8766/research. At the bottom of the page, download the
snapshot and manifest, save with their original names together in a new
directory (for example `artifacts/downloaded`), then run:

```sh
python -m datapulse verify-bundle artifacts/demo.sqlite artifacts/downloaded
```

The full default startup snapshot is downloaded byte-for-byte. Model,
horizon and anomaly controls only select display rows; they do not mutate
the bundle. PHP rejects a mismatch between the snapshot and manifest
before sending either download. Chromium automation performs the downloads
and independently verifies the result with the Python CLI library.

## Human-readable study

The [committed research report](research-study.md) is rendered from the same
snapshot on seed 2026 and 1,200 synthetic rows. Follow Patch 14 in the
README to recreate its exact bytes. It records overall and per-step
forecast evaluation, all forecast horizons and the full anomaly screen.
The lowest pooled MAE is computed from exact error totals divided by the
observation count, not rounded display values; tied baselines are shown
together. Undetermined rates are marked N/A.

Use `python scripts/research_report.py DATABASE NEW_REPORT.md` with the
same optional analysis parameters as the bundle. The output is a fresh,
UTF-8 Markdown report. It supplements rather than replaces the machine
readable bundle; retain the bundle for independent replay.
