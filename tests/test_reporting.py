import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from datapulse.analytics import report
from datapulse.database import import_dataset
from datapulse.dataset import export_dataset
from datapulse.reporting import export_bundle, snapshot, verify_bundle


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "store.sqlite"
        import_dataset("data/example", self.db)

    def test_complete_snapshot_reconciles(self):
        data = snapshot(self.db)
        self.assertEqual(data["analytics"], report(self.db))
        self.assertEqual(data["forecast"]["training_cutoff"], "2025-12")
        self.assertEqual(data["forecast"]["predictions"][0]["month"], "2026-01")
        self.assertEqual(data["backtest"]["origins"], 10)
        self.assertEqual(sum(data["anomalies"]["counts"].values()), 24)

    def test_byte_replay_and_manifest(self):
        a = export_bundle(self.db, self.root / "first", horizon=2, window=4)
        b = export_bundle(self.db, self.root / "second", horizon=2, window=4)
        for name in ("snapshot.json", "manifest.json"):
            self.assertEqual((a / name).read_bytes(), (b / name).read_bytes())
        manifest = json.loads((a / "manifest.json").read_bytes())
        payload = (a / "snapshot.json").read_bytes()
        self.assertEqual(manifest["files"]["snapshot.json"],
                         {"sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)})
        self.assertTrue(verify_bundle(self.db, a, horizon=2, window=4)["verified"])
        with self.assertRaises(ValueError):
            verify_bundle(self.db, a)

    def test_tamper_and_extra_file_rejected(self):
        bundle = export_bundle(self.db, self.root / "bundle")
        extra = bundle / "extra.txt"
        extra.write_text("extra")
        with self.assertRaises(ValueError):
            verify_bundle(self.db, bundle)
        extra.unlink()
        payload = bundle / "snapshot.json"
        payload.write_bytes(payload.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            verify_bundle(self.db, bundle)

    def test_different_source_rejected(self):
        bundle = export_bundle(self.db, self.root / "bundle")
        fixture = self.root / "fixture"
        export_dataset(fixture, seed=123, rows=120)
        db = self.root / "different.sqlite"
        import_dataset(fixture, db)
        with self.assertRaises(ValueError):
            verify_bundle(db, bundle)

    def test_no_overwrite_and_invalid_parameters(self):
        destination = self.root / "bundle"
        export_bundle(self.db, destination)
        with self.assertRaises(FileExistsError):
            export_bundle(self.db, destination)
        self.assertTrue(verify_bundle(self.db, destination)["verified"])
        invalid = self.root / "invalid"
        with self.assertRaises(ValueError):
            export_bundle(self.db, invalid, horizon=7)
        self.assertFalse(invalid.exists())
