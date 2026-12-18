# KPI analytics and time-series reporting

The analytics command reads a verified DataPulse database through a
read-only SQLite transaction. The default inclusive range is 2024-01-01
through 2025-12-31. Optional filters are ANDed:

- `--start`, `--end`: calendar dates within the synthetic period.
- `--store-id`, `--region`: one known fictional store or region.
- `--product-id`, `--category`: one known SKU or category.
- `--channel`: online or store.

All arguments are validated against fixed dimensions and passed to SQL
as bound parameters. Group expressions are fixed by code. The result
contains the filter scope, source SHA-256, currency, KPIs, one row per
calendar month, and five breakdown tables. Breakdown buckets only appear
when facts match; missing months are explicitly zero-filled. Partial
first/last months only include dates inside the selected range.

The seven additive metrics are sales-line count, gross units, returned
units, net units, net revenue, net cost and gross profit. Net revenue,
cost and profit use integer USD cents; see [dataset definitions](dataset.md).
Return-rate basis points = 10,000 times returned / gross units; gross
margin basis points = 10,000 times gross profit / net revenue. Both round
half away from zero. Null means a zero denominator, not a zero rate.
Ratios must not be added across months or groups.

The implementation independently recomputes each filtered group from
base fact rows and refuses inconsistent SQL results, after warehouse
integrity checks. The report is descriptive only: no real customer
behavior, forecasting claims, or commercial recommendations. An export
to a fresh directory produces deterministic JSON and a monthly CSV;
undefined rates are blank in CSV.

The [measured plot](media/monthly-revenue.png) and
[report](media/example-report.json) use seed 2026 and 1,200 fictional
sales lines, generated over the complete 24-month period.
The optional Pillow plotting tool reads the verified SQL report directly;
the chart is not a mockup. The example yields 3,982 gross units,
236 returned units, $162,476.84 net revenue and $90,405.84 gross profit
under the simplified restocked-return assumption.
