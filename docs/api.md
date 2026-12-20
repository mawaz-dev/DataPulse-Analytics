# Local read-only PHP API

Follow the [README](../README.md) to import a verified synthetic database,
then launch via `python scripts/serve.py artifacts/retail.sqlite`.
The Python launcher checks the database and opens the PHP built-in
server on 127.0.0.1. This is a local developer service, not a production
or multi-user endpoint. Do not expose it publicly. Keep the database in a
trusted directory, and stop the server before any warehouse replacement.

GET endpoints (JSON except the root status page):

| Path | Result |
|---|---|
| /api/health | Synthetic provenance and basic connection health |
| /api/options | Supported date range, filter values and provenance |
| /api/report | KPIs, 24-month or selected-range series, and breakdowns |

Report query arguments are `start`, `end`, `store_id`, `region`,
`product_id`, `category`, `channel` (see [analytics definitions](analytics.md)).
Arguments are single-valued, exact known values, URL encoded and ANDed.
Unknown, empty, repeated, malformed and bracketed arguments are rejected.
No arbitrary SQL, data uploads, database path selection or write methods.

The server uses native prepared statements, a read-only PDO connection,
query-only mode and one read transaction. It validates the local
source identity and reconciles group sums. The Python launcher performs
the independent full seed replay; the PHP endpoint does not repeat
that expensive audit per request. The test suite compares full JSON
objects to independent Python analytics for filtered and empty scopes.
Errors are structured JSON (400 invalid filters, 403 invalid Host,
404 unknown route, 405 invalid method, 503 unavailable warehouse).

No authentication, TLS, network deployment or real commerce is provided.
The CI API job installs PHP with SQLite and requires actual HTTP parity
tests; local Python-only checks can skip those tests if PHP is absent.

`GET /api/export` accepts the same validated filters as `/api/report`.
The attachment is a monthly CSV in canonical column order, with integer
cents, basis points and unit counts; undefined ratios are empty. It
contains only canonical month labels and numeric metrics. The response
is computed from the same filtered, read-only report.

### GET /api/research

Returns the versioned full-period snapshot defined in [reporting.md](reporting.md), generated once from the audited warehouse by the Python launcher. No query parameters are accepted. The PHP handler checks the source hash against warehouse provenance and fails closed if the snapshot is missing or mismatched. This is an immutable startup report, not a live forecast; restart the local server after replacing the synthetic warehouse. The UI at `/research` filters and selects already-computed evidence without changing the data.

### GET /api/research/snapshot and GET /api/research/manifest

Download the two original canonical JSON files from the startup bundle; the content disposition names are `snapshot.json` and `manifest.json`. The server validates matching source and parameters, file length and SHA-256 before any research response, returning a generic 503 on mismatch. No query parameters are accepted. The downloads reflect the whole report, not selected UI filters. Save them together in a fresh directory and follow the [replay guide](reporting.md).
