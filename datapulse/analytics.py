"""Filtered, reconciled retail KPIs, complete monthly series and breakdowns."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import csv
from pathlib import Path

from datapulse.database import audit_connection, connect
from datapulse.dataset import (
    CHANNELS, END, PRODUCTS, START, STORES, Sale, canonical_json, summarize,
)

ADDITIVE = ("sales_lines", "gross_units", "returned_units", "net_units",
            "net_revenue_cents", "net_cost_cents", "gross_profit_cents")
AGGREGATE = "COUNT(*) AS sales_lines, " + ", ".join(
    f"COALESCE(SUM({field}), 0) AS {field}" for field in ADDITIVE[1:])
DIMENSIONS = {
    "store_id": frozenset(STORES), "region": frozenset(STORES.values()),
    "product_id": frozenset(PRODUCTS), "category": frozenset(x[0] for x in PRODUCTS.values()),
    "channel": frozenset(CHANNELS),
}


def canonical_date(value):
    if type(value) is not str:
        raise ValueError("Date filter must be an ISO string")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Date filter must be valid YYYY-MM-DD") from exc
    if value != parsed.isoformat() or not START <= parsed <= END:
        raise ValueError("Date filter outside supported synthetic period")
    return parsed


@dataclass(frozen=True)
class Filters:
    start: str = START.isoformat()
    end: str = END.isoformat()
    store_id: str | None = None
    region: str | None = None
    product_id: str | None = None
    category: str | None = None
    channel: str | None = None

    def __post_init__(self):
        if canonical_date(self.start) > canonical_date(self.end):
            raise ValueError("Start date must be on or before end date")
        for key, allowed in DIMENSIONS.items():
            value = getattr(self, key)
            if value is not None and (type(value) is not str or value not in allowed):
                raise ValueError(f"Unknown {key} filter")

    def sql(self):
        clauses = ["sold_on BETWEEN ? AND ?"]
        params = [self.start, self.end]
        for key in DIMENSIONS:
            value = getattr(self, key)
            if value is not None:
                clauses.append(f"{key} = ?")
                params.append(value)
        return " AND ".join(clauses), params


def basis_points(numerator, denominator):
    """Round a fraction to integer basis points, half away from zero."""
    if denominator == 0:
        return None
    sign = -1 if numerator < 0 else 1
    return sign * ((abs(numerator) * 10000 * 2 + denominator) // (2 * denominator))


def with_rates(metrics):
    return {**metrics,
            "return_rate_bps": basis_points(metrics["returned_units"], metrics["gross_units"]),
            "gross_margin_bps": basis_points(metrics["gross_profit_cents"], metrics["net_revenue_cents"])}


def month_range(start, end):
    cursor = canonical_date(start).replace(day=1)
    last = canonical_date(end).replace(day=1)
    while cursor <= last:
        yield cursor.strftime("%Y-%m")
        cursor = date(cursor.year + (cursor.month == 12), cursor.month % 12 + 1, 1)


def dimensions(sale):
    return {"store_id": sale.store_id, "region": STORES[sale.store_id],
            "product_id": sale.product_id, "category": PRODUCTS[sale.product_id][0],
            "channel": sale.channel}


def selected(sale, filters):
    fields = dimensions(sale)
    return filters.start <= sale.sold_on <= filters.end and all(
        getattr(filters, k) is None or getattr(filters, k) == v for k, v in fields.items())


def aggregate(c, filters, *, grouping=None):
    where, params = filters.sql()
    allowed = {"month": "substr(sold_on, 1, 7)", **{k: k for k in DIMENSIONS}}
    if grouping is None:
        return dict(c.execute(f"SELECT {AGGREGATE} FROM sales_line_metrics WHERE {where}", params).fetchone())
    if grouping not in allowed:
        raise ValueError("Unknown grouping")
    expr = allowed[grouping]
    return {r["bucket"]: {k: r[k] for k in ADDITIVE} for r in c.execute(
        f"SELECT {expr} AS bucket, {AGGREGATE} FROM sales_line_metrics "
        f"WHERE {where} GROUP BY {expr} ORDER BY {expr}", params)}


def independently_group(sales, key):
    groups = {}
    for sale in sales:
        value = sale.sold_on[:7] if key == "month" else dimensions(sale)[key]
        groups.setdefault(value, []).append(sale)
    return {k: summarize(v) for k, v in groups.items()}


def report(database, filters=None):
    filters = Filters() if filters is None else filters
    if not isinstance(filters, Filters):
        raise ValueError("Expected validated Filters")
    c = connect(database, readonly=True)
    try:
        c.execute("BEGIN")
        verified = audit_connection(c)
        # Compare SQL results against independent Python arithmetic over base facts,
        # not against the same SQL view.
        rows = c.execute("""SELECT sale_id, sold_on, store_id, product_id, channel,
                            quantity, returned_quantity, discount_cents FROM sales_fact""")
        sales = [sale for r in rows if selected(sale := Sale(*r), filters)]
        kpis = aggregate(c, filters)
        if kpis != summarize(sales):
            raise ValueError("Filtered SQL totals do not reconcile with base facts")
        grouped = {}
        for key in ("month", *DIMENSIONS):
            table = aggregate(c, filters, grouping=key)
            if table != independently_group(sales, key):
                raise ValueError(f"SQL {key} breakdown does not reconcile with base facts")
            if any(sum(values[field] for values in table.values()) != kpis[field] for field in ADDITIVE):
                raise ValueError(f"SQL {key} totals do not reconcile")
            grouped[key] = table
        zero = summarize([])
        monthly = [{"month": month, **with_rates(grouped["month"].get(month, zero))}
                   for month in month_range(filters.start, filters.end)]
        breakdowns = {key: [{"value": k, **with_rates(v)} for k, v in sorted(grouped[key].items())]
                      for key in DIMENSIONS}
        c.execute("COMMIT")
        return {"schema_version": 1, "synthetic_only": True, "currency": verified["currency"],
                "source_sha256": verified["sha256"], "filters": asdict(filters),
                "kpis": with_rates(kpis), "monthly": monthly, "breakdowns": breakdowns}
    finally:
        c.close()


def export_report(result, output):
    path = Path(output)
    path.mkdir(parents=True, exist_ok=False)
    (path / "report.json").write_bytes(canonical_json(result))
    # Numeric-only derived metric fields; labels originate from fixed catalog.
    fields = ("month", *ADDITIVE, "return_rate_bps", "gross_margin_bps")
    with (path / "monthly.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(result["monthly"])
    return result
