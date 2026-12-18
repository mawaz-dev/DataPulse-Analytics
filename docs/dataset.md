# Synthetic dataset contract

A row is one fictional product sales line; there are no customer IDs,
names, addresses, payment information or individual orders. The fixed
catalog has six fictional SKUs in three categories and four fictional
regional stores. Channels are online and store.

| Field | Definition |
|---|---|
| sale_id | Unique SALE- plus six decimal digits |
| sold_on | Canonical ISO date in 2024-01-01 through 2025-12-31 |
| store_id | Fixed store identifier S01–S04 |
| product_id | Fixed SKU P001–P006 |
| channel | online or store |
| quantity | Integer 1–20 sold units |
| returned_quantity | Integer 0 through quantity |
| discount_cents | Integer discount per unit, limited to half list price |

List price and unit cost are fixed in the versioned catalog. Net units
are quantity minus returned quantity. Net revenue is net units times
(list price minus per-unit discount); net cost is net units times catalog
cost, assuming returned items are restocked. Gross profit is revenue
minus cost. No shipping, taxes, fixed expenses, depreciation, delayed
refund accounting or real currency conversion. All values are integer USD
cents. Gross profit is not net business profit.

The generator uses a local seeded random stream, explicit bounds and an
artificial November/December quantity increase, with some randomly
returned quantities. It does not model real customer behavior.
Python 3.12 is the supported reproducibility runtime.
The canonical CSV uses UTF-8, LF and a fixed header. The JSON manifest
records the seed, row count, period, currency, SHA-256 and exact derived
summary. Verification regenerates both the rows and manifest; hashes are
integrity checks, not signatures or claims of author identity.
