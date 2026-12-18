"""Normalized SQLite storage and an audited one-dataset import transaction."""
from __future__ import annotations

from dataclasses import astuple
from pathlib import Path
import sqlite3

from datapulse.dataset import (
    MAX_ROWS, PRODUCTS, STORES, Sale, canonical_json, encode, read_verified, verify_bytes,
)

SCHEMA = Path(__file__).resolve().parents[1] / "sql/schema.sql"
APPLICATION_ID = 0x44504C53  # DPLS
SCHEMA_VERSION = 1
SUMMARY_SQL = """SELECT COUNT(*) AS sales_lines,
    COALESCE(SUM(gross_units), 0) AS gross_units,
    COALESCE(SUM(returned_units), 0) AS returned_units,
    COALESCE(SUM(net_units), 0) AS net_units,
    COALESCE(SUM(net_revenue_cents), 0) AS net_revenue_cents,
    COALESCE(SUM(net_cost_cents), 0) AS net_cost_cents,
    COALESCE(SUM(gross_profit_cents), 0) AS gross_profit_cents
    FROM sales_line_metrics"""


def connect(path, *, readonly=False):
    path = Path(path).resolve()
    target = path.as_uri() + "?mode=ro" if readonly else str(path)
    c = sqlite3.connect(target, uri=readonly, isolation_level=None, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    c.execute("PRAGMA trusted_schema = OFF")
    if readonly:
        c.execute("PRAGMA query_only = ON")
    return c


def identity(c):
    return (c.execute("PRAGMA application_id").fetchone()[0],
            c.execute("PRAGMA user_version").fetchone()[0])


def install_schema(c):
    # Connection already holds a write transaction. Do not use executescript,
    # which can implicitly commit a transaction.
    pending = ""
    for line in SCHEMA.read_text(encoding="utf-8").splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            c.execute(pending)
            pending = ""
    if pending.strip():
        raise ValueError("Incomplete schema SQL")
    c.execute(f"PRAGMA application_id = {APPLICATION_ID}")
    c.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    c.executemany("INSERT INTO product VALUES (?, ?, ?, ?)",
                  [(key, *value) for key, value in PRODUCTS.items()])
    c.executemany("INSERT INTO store VALUES (?, ?)", STORES.items())


def audit_connection(c):
    if identity(c) != (APPLICATION_ID, SCHEMA_VERSION):
        raise ValueError("Not a supported DataPulse database")
    if [r[0] for r in c.execute("PRAGMA quick_check")] != ["ok"]:
        raise ValueError("SQLite integrity check failed")
    if c.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("Foreign key integrity check failed")
    if {r[0]: tuple(r)[1:] for r in c.execute("SELECT * FROM product")} != PRODUCTS:
        raise ValueError("Product catalog mismatch")
    if {r[0]: r[1] for r in c.execute("SELECT * FROM store")} != STORES:
        raise ValueError("Store catalog mismatch")
    metadata = c.execute("SELECT id, source_sha256, manifest_json FROM source_dataset").fetchall()
    if len(metadata) != 1 or metadata[0]["id"] != 1:
        raise ValueError("Missing or duplicate source metadata")
    # Reads are from a single transaction. Reconstruct rows from the normalized
    # facts without trusting derived values or a user-provided manifest.
    count = c.execute("SELECT count(*) FROM sales_fact").fetchone()[0]
    if not 100 <= count <= MAX_ROWS:
        raise ValueError("Database row count exceeds synthetic contract")
    rows = c.execute("""SELECT sale_id, sold_on, store_id, product_id, channel,
                quantity, returned_quantity, discount_cents FROM sales_fact
                ORDER BY sale_id""").fetchall()
    sales = [Sale(*row) for row in rows]
    _, info = verify_bytes(encode(sales), metadata[0]["manifest_json"].encode("utf-8"))
    if info["sha256"] != metadata[0]["source_sha256"]:
        raise ValueError("Source fingerprint mismatch")
    actual = dict(c.execute(SUMMARY_SQL).fetchone())
    if actual != info["summary"]:
        raise ValueError("SQL metrics do not reconcile with verified source")
    return info


def audit_database(path):
    c = connect(path, readonly=True)
    try:
        c.execute("BEGIN")
        info = audit_connection(c)
        c.execute("COMMIT")
        return {"status": "verified", "synthetic_only": True, "source_sha256": info["sha256"],
                "summary": info["summary"]}
    finally:
        c.close()


def import_dataset(dataset, db_path):
    sales, info = read_verified(dataset)
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = connect(path)
    try:
        c.execute("BEGIN IMMEDIATE")
        current = identity(c)
        if current == (0, 0):
            if c.execute("SELECT 1 FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                raise ValueError("Refusing to initialize a nonempty unrelated SQLite database")
            install_schema(c)
            c.executemany("INSERT INTO sales_fact VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                          [astuple(s) for s in sales])
            c.execute("INSERT INTO source_dataset VALUES (1, ?, ?)",
                      (info["sha256"], canonical_json(info).decode("utf-8")))
            status = "imported"
        elif current == (APPLICATION_ID, SCHEMA_VERSION):
            metadata = c.execute("SELECT source_sha256 FROM source_dataset WHERE id=1").fetchone()
            if metadata is None or metadata[0] != info["sha256"]:
                raise ValueError("Database contains a different dataset; use a fresh file")
            status = "already_imported"
        else:
            raise ValueError("Unsupported database identity or schema version")
        if audit_connection(c) != info:
            raise ValueError("Database audit differs from the incoming dataset")
        c.execute("COMMIT")
        return {"status": status, "synthetic_only": True, "source_sha256": info["sha256"],
                "summary": info["summary"]}
    except BaseException:
        if c.in_transaction:
            c.execute("ROLLBACK")
        raise
    finally:
        c.close()
