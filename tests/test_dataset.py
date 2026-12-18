import dataclasses
import json
from pathlib import Path
import tempfile
import unittest

from datapulse.dataset import (
    PRODUCTS, Sale, decode, encode, export_dataset, generate, read_verified, summarize, validate,
)


class DatasetTests(unittest.TestCase):
    def test_determinism_and_seed(self):
        self.assertEqual(encode(generate(42, 120)), encode(generate(42, 120)))
        self.assertNotEqual(encode(generate(42, 120)), encode(generate(43, 120)))

    def test_roundtrip_and_unique_ids(self):
        sales = generate(42, 120)
        self.assertEqual(decode(encode(sales)), sales)
        self.assertEqual(len({s.sale_id for s in sales}), 120)

    def test_invalid_generation_settings(self):
        for seed, rows in ((-1, 120), (True, 120), (42, 99), (42, 100001), (42, False)):
            with self.subTest(seed=seed, rows=rows), self.assertRaises(ValueError):
                generate(seed, rows)

    def test_invalid_sale(self):
        s = generate(42, 100)[0]
        for change in ({"sale_id": "1"}, {"sold_on": "2024-02-30"}, {"sold_on": "2023-01-01"},
                       {"product_id": "P999"}, {"store_id": "X"}, {"channel": "web"},
                       {"quantity": True}, {"returned_quantity": 21}, {"discount_cents": 100000}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate(dataclasses.replace(s, **change))

    def test_exact_money_math(self):
        s = Sale("SALE-000001", "2024-12-01", "S01", "P001", "online", 5, 2, 100)
        self.assertEqual(s.revenue_cents, (2499 - 100) * 3)
        self.assertEqual(s.cost_cents, 950 * 3)
        self.assertEqual(summarize([s])["gross_profit_cents"], 4347)
        returned = dataclasses.replace(s, returned_quantity=5)
        self.assertEqual(returned.revenue_cents, 0)
        self.assertEqual(returned.cost_cents, 0)

    def test_duplicate_and_noncanonical_csv(self):
        sales = generate(1, 100)
        with self.assertRaises(ValueError):
            encode([sales[0], sales[0]])
        raw = encode(sales)
        for bad in (raw.replace(b"\n", b"\r\n"), raw.replace(b"sale_id", b"unknown", 1), raw + b"\n"):
            with self.subTest(bad=bad[:40]), self.assertRaises(ValueError):
                decode(bad)

    def test_verified_sample(self):
        sales, info = read_verified("data/example")
        self.assertEqual(len(sales), 120)
        self.assertEqual(summarize(sales), info["summary"])

    def test_tamper_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp) / "dataset"
            export_dataset(directory, seed=17, rows=160)
            self.assertEqual(read_verified(directory)[1]["rows"], 160)
            with self.assertRaises(FileExistsError):
                export_dataset(directory)
            manifest = directory / "manifest.json"
            original = manifest.read_bytes()
            altered = json.loads(original)
            altered["synthetic_only"] = False
            manifest.write_text(json.dumps(altered))
            with self.assertRaises(ValueError):
                read_verified(directory)
            manifest.write_bytes(original)
            csv = directory / "sales.csv"
            csv.write_bytes(csv.read_bytes().replace(b"SALE-000001", b"SALE-999999", 1))
            with self.assertRaises(ValueError):
                read_verified(directory)

    def test_money_conservation_many_seeds(self):
        for seed in range(8):
            sales = generate(seed, 160)
            r = summarize(sales)
            self.assertEqual(r["gross_units"], r["returned_units"] + r["net_units"])
            self.assertEqual(r["net_revenue_cents"] - r["net_cost_cents"], r["gross_profit_cents"])
            self.assertTrue(all(s.product_id in PRODUCTS for s in sales))
