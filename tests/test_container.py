import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from datapulse.analytics import report
from datapulse.database import audit_database
from scripts.container_start import prepare_demo
from scripts.serve import start_server


class ContainerTests(unittest.TestCase):
    def test_deterministic_demo_and_readonly_file(self):
        with tempfile.TemporaryDirectory() as left, tempfile.TemporaryDirectory() as right:
            a, b = prepare_demo(left), prepare_demo(right)
            self.assertEqual(report(a), report(b))
            self.assertEqual(a.stat().st_mode & 0o777, 0o400)
            self.assertEqual(audit_database(a)["summary"]["sales_lines"], 1200)

    def test_bind_is_loopback_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = prepare_demo(tmp)
            with patch("scripts.serve.shutil.which", return_value="/php"), \
                 patch("scripts.serve.subprocess.run"), patch("scripts.serve.os.execve") as execute:
                start_server(db)
                self.assertIn("127.0.0.1:8766", execute.call_args.args[1])
                start_server(db, container=True)
                self.assertIn("0.0.0.0:8766", execute.call_args.args[1])
                self.assertEqual(execute.call_args.args[2]["DP_PORT"], "8766")
                self.assertIn("DP_RESEARCH_SNAPSHOT", execute.call_args.args[2])

    def test_invalid_port_rejected(self):
        with self.assertRaises(ValueError):
            start_server(Path("/nonexistent"), 80)
