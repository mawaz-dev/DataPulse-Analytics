# DataPulse Analytics

A full-stack business analytics research project for reproducible retail analysis, KPI monitoring, interactive dashboards and forecasting. DataPulse will use deterministic fictional transaction data; it is not a live commerce or financial reporting system. No customer identities, payment details, credentials or private business records are required.

## Planned architecture

- Python: seeded data generation, provenance, validation, ingestion, reproducible statistics and forecasting.
- SQLite and SQL: constrained relational tables, transactional imports and indexed analytic queries.
- PHP: read-only local API using prepared queries and bounded filters.
- HTML, CSS and JavaScript: accessible responsive dashboard and interactive charts.
- Tests and CI: data contracts, SQL reconciliation, API/browser integration, deployment and an audited source release.

## Milestones

1. Validated seeded transactions and provenance.
2. Relational storage and atomic idempotent imports.
3. Reconciled KPI analytics and time-series aggregation.
4. Filtered PHP API and integration tests.
5. Responsive dashboard and interactive visualizations.
6. Dimensional drill-down and export.
7. Time-aware forecast baseline.
8. Forecast evaluation and backtesting.
9. Anomaly analysis.
10. Reproducible reporting.
11. Browser walkthrough and accessibility tests.
12. Robustness and security hardening.
13. Local container deployment.
14. End-to-end research report and actual media.
15. Audited final source release.

Each milestone will land with runnable source, tests and documented limitations. Metrics will be defined in integer cents and units, using fictional data only. The development milestones below include executable examples as they land.

## Patch 01 — Seeded data and verified provenance

Prerequisite: Python 3.12; no third-party packages are needed for the core
pipeline. From the repository root:

```sh
python -m unittest discover -s tests -v
python -m datapulse verify data/example
python -m datapulse generate --seed 2026 --rows 1200 --output artifacts/dataset
python -m datapulse verify artifacts/dataset
```

The generated directory contains `sales.csv` and `manifest.json`. Use a
new output directory each time. Verification checks canonical encoding,
row validity, duplicate IDs, exact SHA-256 and regeneration from the
recorded seed and row count. The committed example has 120 fictional
sales lines, 384 gross units, 20 returned units and 364 net units.
All money uses integer USD cents. See the
[data dictionary and accounting definitions](docs/dataset.md),
[architecture](docs/architecture.md), and
[development progress](docs/portfolio-progress.md).

No real business outcomes or forecast performance are implied by the
artificial seasonal quantity pattern.

## Patch 02 — Normalized SQLite warehouse

```sh
python -m datapulse import-db data/example --database artifacts/retail.sqlite
python -m datapulse import-db data/example --database artifacts/retail.sqlite
python -m datapulse audit-db artifacts/retail.sqlite
```

The first import commits the catalog, normalized facts and source manifest
in one transaction after audit. Repeating that import returns
`already_imported` without duplicate rows. A different dataset requires
a fresh database path. Read-only audit reconstructs and replays the
source from SQL facts and reconciles count, unit and cent totals.
See [warehouse design and accounting](docs/warehouse.md).

## Patch 03 — Reconciled KPI analytics and monthly trends

```sh
python -m datapulse analytics artifacts/retail.sqlite --output artifacts/report
python -m datapulse analytics artifacts/retail.sqlite --start 2025-01-01 --end 2025-12-31 --category Home --channel online
```

Analytics returns exact integer-cent totals, additive dimensional
breakdowns and every calendar month in the inclusive date range (zero
filled if empty). Ratios use integer basis points, with null for zero
denominators. Each SQL total and group is independently recalculated
from verified base facts.

Generate a larger fictional dataset and plot its measured monthly
revenue and gross profit:

```sh
python -m pip install -r requirements-media.txt
python -m datapulse generate --seed 2026 --rows 1200 --output artifacts/plot-data
python -m datapulse import-db artifacts/plot-data --database artifacts/plot.sqlite
python scripts/plot_monthly.py artifacts/plot.sqlite --output artifacts/monthly-revenue.png
```

![Actual monthly revenue and gross profit on a seeded 1,200-line fictional dataset](docs/media/monthly-revenue.png)

[Machine-readable example report](docs/media/example-report.json) ·
[Example monthly CSV](docs/media/example-monthly.csv) ·
[Analytics definitions and filter guide](docs/analytics.md).

## Patch 04 — Read-only PHP API

Install 64-bit PHP 8.3+ with PDO_SQLite in addition to Python 3.12.
Generate/import a fictional dataset as above, then run:

```sh
python scripts/serve.py artifacts/retail.sqlite
```

The launcher verifies the database and starts the server on loopback.
Open http://127.0.0.1:8766/api/health or
http://127.0.0.1:8766/api/report. Example filtered request:

```sh
curl "http://127.0.0.1:8766/api/report?start=2025-01-01&end=2025-12-31&category=Home&channel=online"
DP_REQUIRE_PHP=1 python -m unittest discover -s tests -p 'test_api.py' -v
```

The server accepts GET only, strict known filters and loopback Host
values. SQL values use bound parameters and the SQLite connection is
read-only. Stop with Ctrl+C. See [API contract](docs/api.md).

## Patch 05 — Responsive web dashboard

Launch the verified local application using `python scripts/serve.py artifacts/retail.sqlite`
and open http://127.0.0.1:8766/. The dashboard displays exact KPIs,
monthly revenue/profit, category shares and an accessible monthly data
table. Apply filters or reset the view; the dashboard uses the same bound
API queries as the CLI. All data are fictional.

Run the browser walkthrough and generate real screenshot/video evidence:

```sh
python -m pip install playwright==1.51.0
python -m playwright install chromium
python scripts/dashboard_walkthrough.py
```

The walkthrough verifies desktop and mobile layouts, filtered and reset
totals against the independent Python reference and checks for browser
errors. It stores the actual browser captures in
`artifacts/dashboard-walkthrough/`; GitHub Actions uploads the same evidence.

## Patch 06 — Drill down and export

Choose a breakdown dimension (category, product, store, region or
channel), then select a group to set its filter. The CSV download
reflects the last successfully loaded report, not unapplied form fields.
CSV columns use exact integer cents, units and basis points, and missing
ratios are blank. The browser test downloads and reconciles the export.

## Patch 07 — Time-aware forecast baselines

```sh
python -m datapulse forecast artifacts/retail.sqlite --cutoff 2025-06 --horizon 3
```

The three baseline methods forecast monthly net revenue in integer cents:
last observation, same month one year earlier, and least-squares linear
trend. Only complete months at or before the cutoff are supplied to the
models. Trend forecasts are rounded to nearest cent (ties to even) and
clamped at zero. This is a synthetic research exercise, not a real
business prediction. See [forecast assumptions](docs/forecast.md).

## Patch 08 — Rolling-origin forecast evaluation

```sh
python -m datapulse backtest artifacts/retail.sqlite --horizon 3 --min-train 12
```

Each origin trains on an expanding chronological prefix and predicts
the next complete months, then compares with observed fictional revenue.
The output includes all predictions and actuals and per-horizon and
pooled MAE/WAPE for each baseline. Overlapping target months are separate
forecast-origin/step observations, not independent samples.
[Reproducible benchmark](docs/media/example-backtest.json) ·
[Evaluation details](docs/forecast.md).

### Real dashboard captures

![Dashboard running in Chromium on the seeded fictional warehouse](docs/media/dashboard-overview.jpg)

[Mobile view](docs/media/dashboard-mobile.jpg) ·
[Channel drill-down](docs/media/dashboard-drilldown.jpg) ·
[Recorded browser walkthrough (MP4, 5 seconds)](docs/media/dashboard-walkthrough.mp4)

The images and video are real browser captures from the passing
[Patch 06 walkthrough](https://github.com/mawaz-dev/DataPulse-Analytics/actions/runs/50385043709)
(seed 2026, 1,200 fictional transaction lines), not mockups.

## Patch 09 — Robust anomaly screening

```sh
python -m datapulse anomalies artifacts/retail.sqlite --window 6 --floor-cents 10000
```

The screen compares monthly net revenue against the previous six complete
months, using their median and median absolute deviation (MAD). A minimum
threshold avoids treating trivial differences or zero MAD as automatic
signals. The report includes all months, warmup status, the baseline,
threshold, deviation and high/low/within classification.
[Method and limits](docs/anomalies.md) ·
[Verified synthetic example](docs/media/example-anomalies.json).

Anomaly flags describe deviations, not fraud, security incidents, proven
business problems or a statistical guarantee.

## Reproducible analysis bundle

Export a full audited analysis snapshot (KPIs, forecasts, backtests and anomalies) and verify it by replaying the same synthetic warehouse. See [reporting guide](docs/reporting.md).

```sh
python -m datapulse report-bundle artifacts/retail.sqlite artifacts/bundle
python -m datapulse verify-bundle artifacts/retail.sqlite artifacts/bundle
```

## Patch 11 — Forecast and anomaly research dashboard

Run `python scripts/serve.py artifacts/retail.sqlite`, then open [the local research dashboard](http://127.0.0.1:8766/research) or select **Forecast & anomalies** from the retail overview. The page shows the full-period audited startup snapshot, independent of overview filters. Select a forecasting baseline, a validation horizon, or anomaly status. Exact tables accompany the chart. Use fictional source data only; restart the server after changing the warehouse. See [API contract](docs/api.md) and [reporting guide](docs/reporting.md).

## Patch 12 — Browser-to-CLI replay and integrity validation

The research dashboard downloads the original snapshot and manifest. Store both
files in the same new directory, then follow the [replay guide](docs/reporting.md).
The API checks the source hash and payload integrity before sending the bytes.

![Actual forecast dashboard with linear trend selected](docs/media/research.jpg)

[Validation and anomaly detail](docs/media/research-anomalies.jpg) ·
[Mobile research view](docs/media/research-mobile.jpg) ·
[Real Chromium walkthrough (MP4)](docs/media/research-walkthrough.mp4)

Captures show the passing Patch 11 browser walkthrough before the export links
were added; Patch 12 extends the same real browser test to verify both downloads.
[Capture provenance](docs/media/research-capture.md).

## Patch 13 — Local container deployment

Run the complete fictional dashboard without installing PHP or Python on
the host (Docker required). Build and run with the loopback-only port,
non-root user, read-only filesystem and ephemeral warehouse as described
in the [container guide](docs/container.md). The automated smoke test
compares the running HTTP endpoints and exported research bundle with the
independent Python pipeline.

## Patch 14 — Reproducible research report

Read the [complete synthetic research study](docs/research-study.md),
including the reconciled KPIs, 24 monthly observations, rolling-origin
baseline comparison, full future baseline values and past-only anomaly
screen. Each reported value is generated by the audited Python pipeline.

```sh
python -m datapulse generate --seed 2026 --rows 1200 --output artifacts/study-data
python -m datapulse import-db artifacts/study-data --database artifacts/study.sqlite
python scripts/research_report.py artifacts/study.sqlite artifacts/study.md
cmp artifacts/study.md docs/research-study.md
```

See the measured chart and original real dashboard captures above for
visual evidence on the same seeded example. Changing inputs or analysis
parameters changes the report; use a fresh output path. No findings
generalize to real businesses.

## Patch 15 — Audited source distribution

The final milestone adds a deterministic source ZIP with a commit-bound
manifest and per-file SHA-256 checksums, independently replayed directly
from committed Git objects. The CI workflow verifies the archive and
publishes the exact ZIP and checksum summary as an Actions artifact.
See the [release guide](docs/release.md) for downloading and verifying
the source, then follow the local or container setup instructions.

All fifteen development milestones are implemented for this fictional
research prototype. Use the verified synthetic data only; no production
deployment or real-business performance claim is made.
