"""Seeded retail transactions, strict canonical CSV and dataset provenance."""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import date, timedelta
import hashlib
import io
import json
from pathlib import Path
import random
import re
import shutil

START = date(2024, 1, 1)
END = date(2025, 12, 31)
CURRENCY = "USD"
VERSION = 1
MAX_ROWS = 100_000
MAX_BYTES = 20_000_000
PRODUCTS = {
    "P001": ("Accessories", 2499, 950),
    "P002": ("Accessories", 4999, 1800),
    "P003": ("Home", 3299, 1400),
    "P004": ("Home", 8999, 4200),
    "P005": ("Office", 1999, 700),
    "P006": ("Office", 6499, 2600),
}
STORES = {"S01": "North", "S02": "South", "S03": "East", "S04": "West"}
CHANNELS = ("online", "store")


@dataclass(frozen=True)
class Sale:
    sale_id: str
    sold_on: str
    store_id: str
    product_id: str
    channel: str
    quantity: int
    returned_quantity: int
    discount_cents: int

    @property
    def net_units(self):
        return self.quantity - self.returned_quantity

    @property
    def revenue_cents(self):
        return self.net_units * (PRODUCTS[self.product_id][1] - self.discount_cents)

    @property
    def cost_cents(self):
        return self.net_units * PRODUCTS[self.product_id][2]


FIELDS = tuple(Sale.__dataclass_fields__)
NUMERIC = ("quantity", "returned_quantity", "discount_cents")


def validate(sale):
    if not isinstance(sale, Sale):
        raise ValueError("Expected a Sale")
    if type(sale.sale_id) is not str or not re.fullmatch(r"SALE-[0-9]{6}", sale.sale_id):
        raise ValueError("Invalid sale ID")
    if type(sale.sold_on) is not str:
        raise ValueError("Invalid date")
    try:
        day = date.fromisoformat(sale.sold_on)
    except ValueError as exc:
        raise ValueError("Invalid date") from exc
    if day.isoformat() != sale.sold_on or not START <= day <= END:
        raise ValueError("Date outside canonical synthetic period")
    if (any(type(x) is not str for x in (sale.store_id, sale.product_id, sale.channel))
            or sale.store_id not in STORES or sale.product_id not in PRODUCTS or sale.channel not in CHANNELS):
        raise ValueError("Unknown catalog dimension")
    if any(type(getattr(sale, x)) is not int for x in NUMERIC):
        raise ValueError("Integer quantities and cents required")
    if not 1 <= sale.quantity <= 20 or not 0 <= sale.returned_quantity <= sale.quantity:
        raise ValueError("Invalid quantities")
    if not 0 <= sale.discount_cents <= PRODUCTS[sale.product_id][1] // 2:
        raise ValueError("Discount exceeds synthetic catalog limit")
    return sale


def generate(seed=42, rows=1200):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    if type(rows) is not int or not 100 <= rows <= MAX_ROWS:
        raise ValueError(f"Rows must be in [100, {MAX_ROWS}]")
    rng = random.Random(seed)
    result = []
    for i in range(1, rows + 1):
        day = START + timedelta(days=rng.randrange((END - START).days + 1))
        store = rng.choice(tuple(STORES))
        product = rng.choice(tuple(PRODUCTS))
        channel = rng.choice(CHANNELS)
        # Seasonal quantity effect is deliberately artificial, not real retail evidence.
        quantity = rng.randint(1, 5) + (2 if day.month in (11, 12) else 0)
        returned = rng.randint(1, quantity) if rng.randrange(12) == 0 else 0
        discount = PRODUCTS[product][1] * rng.choice((0, 0, 5, 10, 20)) // 100
        result.append(validate(Sale(f"SALE-{i:06d}", day.isoformat(), store, product, channel,
                                    quantity, returned, discount)))
    return result


def encode(sales):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    seen = set()
    for sale in sales:
        validate(sale)
        if sale.sale_id in seen:
            raise ValueError("Duplicate sale ID")
        seen.add(sale.sale_id)
        writer.writerow(asdict(sale))
    if not 1 <= len(seen) <= MAX_ROWS:
        raise ValueError("Invalid record count")
    return stream.getvalue().encode("utf-8")


def decode(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("CSV size exceeds limit")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("Unexpected CSV header")
        result = []
        for row in reader:
            if None in row or any(row[x] is None for x in FIELDS):
                raise ValueError("Invalid CSV width")
            for field in NUMERIC:
                if not re.fullmatch(r"(?:0|[1-9][0-9]{0,6})", row[field]):
                    raise ValueError("Noncanonical integer field")
                row[field] = int(row[field])
            result.append(validate(Sale(**row)))
            if len(result) > MAX_ROWS:
                raise ValueError("Too many rows")
        if encode(result) != raw:
            raise ValueError("Noncanonical CSV encoding")
        return result
    except (UnicodeError, csv.Error, TypeError) as exc:
        raise ValueError("Malformed CSV") from exc


def summarize(sales):
    units = sum(s.quantity for s in sales)
    returns = sum(s.returned_quantity for s in sales)
    revenue = sum(s.revenue_cents for s in sales)
    cost = sum(s.cost_cents for s in sales)
    return {"sales_lines": len(sales), "gross_units": units, "returned_units": returns,
            "net_units": units - returns, "net_revenue_cents": revenue, "net_cost_cents": cost,
            "gross_profit_cents": revenue - cost}


def canonical_json(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def manifest(seed, sales, raw):
    return {"schema_version": VERSION, "synthetic_only": True, "seed": seed, "rows": len(sales),
            "currency": CURRENCY, "period_start": START.isoformat(), "period_end": END.isoformat(),
            "sha256": hashlib.sha256(raw).hexdigest(), "summary": summarize(sales)}


def export_dataset(directory, *, seed=42, rows=1200):
    sales = generate(seed, rows)
    raw = encode(sales)
    info = manifest(seed, sales, raw)
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=False)
    try:
        (path / "sales.csv").write_bytes(raw)
        (path / "manifest.json").write_bytes(canonical_json(info))
    except BaseException:
        shutil.rmtree(path)
        raise
    return info


def read_verified(directory):
    """Read once, validate the exact bytes, and prove they reproduce from the seed."""
    path = Path(directory)
    files = [path / "manifest.json", path / "sales.csv"]
    if any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError("Expected regular dataset files")
    if files[0].stat().st_size > 100_000 or files[1].stat().st_size > MAX_BYTES:
        raise ValueError("Dataset file size exceeds limit")
    encoded, raw = (p.read_bytes() for p in files)
    return verify_bytes(raw, encoded)


def verify_bytes(raw, encoded):
    """Validate and reproduce an in-memory canonical dataset and manifest."""
    try:
        info = json.loads(encoded)
        if type(info) is not dict or type(info["seed"]) is not int or type(info["rows"]) is not int:
            raise ValueError("Invalid manifest schema")
        sales = decode(raw)
        actual = manifest(info["seed"], sales, raw)
        if canonical_json(actual) != encoded or encode(generate(info["seed"], info["rows"])) != raw:
            raise ValueError("Dataset provenance or integrity mismatch")
        return sales, actual
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid manifest") from exc
