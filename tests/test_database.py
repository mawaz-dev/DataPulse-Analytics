from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from datapulse.database import audit_database, connect, import_dataset
from datapulse.dataset import export_dataset, read_verified


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "retail.sqlite"

    def test_atomic_import_and_idempotence(self):
        expected = read_verified("data/example")[1]
        first = import_dataset("data/example", self.db)
        self.assertEqual(first["status"], "imported")
        self.assertEqual(first["summary"], expected["summary"])
        second = import_dataset("data/example", self.db)
        self.assertEqual(second["status"], "already_imported")
        self.assertEqual(second["summary"], first["summary"])
        audited = audit_database(self.db)
        self.assertEqual(audited["source_sha256"], expected["sha256"])
        self.assertEqual(audited["summary"], expected["summary"])

    def test_other_dataset_rejected_without_mutation(self):
        before = import_dataset("data/example", self.db)
        data = self.root / "alternate"
        export_dataset(data, seed=919, rows=120)
        with self.assertRaisesRegex(ValueError, "different dataset"):
            import_dataset(data, self.db)
        self.assertEqual(audit_database(self.db)["summary"], before["summary"])
        self.assertEqual(audit_database(self.db)["source_sha256"], before["source_sha256"])

    def test_invalid_source_does_not_create_database(self):
        data = self.root / "bad"
        export_dataset(data)
        (data / "sales.csv").write_text("bad")
        with self.assertRaises(ValueError):
            import_dataset(data, self.db)
        self.assertFalse(self.db.exists())

    def test_failed_audit_rolls_back_schema_and_facts(self):
        with patch("datapulse.database.audit_connection", side_effect=ValueError("forced audit failure")):
            with self.assertRaisesRegex(ValueError, "forced audit failure"):
                import_dataset("data/example", self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM sqlite_schema").fetchone()[0], 0)
        self.assertEqual(import_dataset("data/example", self.db)["status"], "imported")

    def test_foreign_database_is_preserved(self):
        with sqlite3.connect(self.db) as c:
            c.execute("CREATE TABLE unrelated (value TEXT)")
            c.execute("INSERT INTO unrelated VALUES ('preserve')")
        with self.assertRaisesRegex(ValueError, "unrelated"):
            import_dataset("data/example", self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("SELECT value FROM unrelated").fetchone()[0], "preserve")
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 0)

    def test_sql_constraints(self):
        import_dataset("data/example", self.db)
        c = connect(self.db)
        try:
            base = ["SALE-999999", "2024-08-01", "S01", "P001", "online", 1, 0, 0]
            for i, value in ((2, "bad"), (3, "bad"), (4, "bad"), (5, 0), (6, 2),
                             (7, 2500), (1, "2024-02-30"), (0, "bad")):
                row = base.copy()
                row[i] = value
                with self.subTest(row=row), self.assertRaises(sqlite3.IntegrityError):
                    c.execute("INSERT INTO sales_fact VALUES (?,?,?,?,?,?,?,?)", row)
        finally:
            c.close()
        self.assertEqual(audit_database(self.db)["summary"]["sales_lines"], 120)

    def test_tampered_fact_and_catalog_rejected(self):
        import_dataset("data/example", self.db)
        c = connect(self.db)
        try:
            c.execute("UPDATE sales_fact SET quantity=20 WHERE sale_id='SALE-000001'")
            with self.assertRaises(ValueError):
                audit_database(self.db)
            c.execute("UPDATE product SET price_cents=price_cents+1 WHERE product_id='P001'")
            with self.assertRaisesRegex(ValueError, "catalog"):
                audit_database(self.db)
        finally:
            c.close()

    def test_readonly_connection_rejects_write(self):
        import_dataset("data/example", self.db)
        c = connect(self.db, readonly=True)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                c.execute("DELETE FROM sales_fact")
        finally:
            c.close()
