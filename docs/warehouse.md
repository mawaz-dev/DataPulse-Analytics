# SQLite warehouse

Use the import and audit commands in the [README](../README.md). Python
3.12's SQLite build must support STRICT tables (SQLite 3.37 or later).
The schema lives in [sql/schema.sql](../sql/schema.sql).

- product: SKU, category, fixed list price and cost in cents.
- store: fictional store ID and regional label.
- sales_fact: validated sales lines joined to both dimensions by foreign
  keys. Date, channel, quantity, return and discount constraints are enforced.
- source_dataset: exactly one synthetic provenance manifest and hash.
- sales_line_metrics: read-only derived quantities and accounting amounts.

The importer verifies the complete canonical source before opening a
database. A write transaction creates schema and catalog, bulk-inserts
facts using bound parameters, and independently audits the normalized
rows and SQL totals before commit. Repeating the same verified source
audits and leaves the facts unchanged. A different source or a foreign
database is rejected rather than altered. A failed transaction rolls
back schema and inserts; an empty SQLite file may remain if a new file
was opened. Readers use an explicit read-only transaction and compare
catalogs, source regeneration, SHA-256, referential integrity and totals.

The schema indexes dates and frequent store/product/channel filters.
A single-source design avoids colliding synthetic sale IDs across seeds.
This is a local single-writer educational warehouse, not a multi-tenant
service, permission boundary, or cryptographic signature. Keep the
database file in a trusted workspace and do not import personal data.
