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
