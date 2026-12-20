"""Real HTTP integration and Python/PHP parity; CI requires PHP PDO_SQLite."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlencode
from http.client import HTTPConnection
from datapulse.analytics import Filters, report
from datapulse.database import import_dataset


def php_available():
    php = shutil.which("php")
    return php is not None and subprocess.run(
        [php, "-r", 'exit(PHP_INT_SIZE === 8 && PHP_VERSION_ID >= 80300 && extension_loaded("pdo_sqlite") ? 0 : 1);']
    ).returncode == 0


if os.environ.get("DP_REQUIRE_PHP") == "1" and not php_available():
    raise RuntimeError("Required PHP PDO_SQLite runtime unavailable")


@unittest.skipUnless(php_available(), "PHP 8.3+ PDO_SQLite unavailable")
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "warehouse.sqlite"
        import_dataset("data/example", cls.db)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        cls.proc = subprocess.Popen([sys.executable, "scripts/serve.py", str(cls.db), "--port", str(cls.port)],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if cls.proc.poll() is not None:
                    raise RuntimeError("PHP API exited early")
                try:
                    if cls.request("/api/health")[0] == 200:
                        break
                except OSError:
                    time.sleep(0.05)
            else:
                raise RuntimeError("PHP API did not start")
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.temp.cleanup()

    @classmethod
    def request(cls, path, method="GET", headers=None):
        conn = HTTPConnection("127.0.0.1", cls.port, timeout=4)
        try:
            conn.request(method, path, headers=headers or {})
            r = conn.getresponse()
            return r.status, json.loads(r.read()), dict(r.getheaders())
        finally:
            conn.close()

    def test_health_options_and_headers(self):
        status, info, headers = self.request("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(info["synthetic_only"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        status, options, _ = self.request("/api/options")
        self.assertEqual(status, 200)
        self.assertEqual(options["dimensions"]["channel"], ["online","store"])

    def test_python_php_report_parity(self):
        for filters in (Filters(), Filters(start="2024-03-01", end="2025-02-10", category="Home", channel="online"),
                        Filters(start="2024-02-01", end="2024-04-30", region="South", store_id="S01"),
                        Filters(start="2024-01-01", end="2024-01-01", product_id="P001")):
            q = urlencode({k:v for k,v in vars(filters).items() if v is not None})
            with self.subTest(q=q):
                status, result, _ = self.request("/api/report?" + q)
                self.assertEqual(status, 200)
                self.assertEqual(result, report(self.db, filters))

    def test_invalid_queries(self):
        for q in ("start=2024-02-30","start=2025-01-01&end=2024-01-01","channel=web",
                  "region=North&region=South","region%5B%5D=North","x=1","region=","start=%00",
                  "category=%27%20OR%201%3D1","channel=%xx","channel=online&",
                  "x="+"a"*520):
            with self.subTest(q=q):
                self.assertEqual(self.request("/api/report?" + q)[0], 400)
        self.assertEqual(self.request("/api/health?x=1")[0], 400)

    def test_request_contract_and_no_mutation(self):
        self.assertEqual(self.request("/api/report", method="POST")[0], 405)
        self.assertEqual(self.request("/api/report", headers={"Host":"example.com"})[0], 403)
        self.assertEqual(self.request("/api/unknown")[0], 404)
        self.assertEqual(self.request("/%2e%2e/manifest.json")[0], 400)
        self.assertEqual(self.request("/api/report")[1]["kpis"]["sales_lines"], 120)

    def test_filtered_csv_export(self):
        import csv
        params = Filters(start="2025-01-01", category="Home")
        q = urlencode({k:v for k,v in vars(params).items() if v is not None})
        conn = HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            conn.request("GET", "/api/export?" + q)
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn("text/csv", response.getheader("Content-Type"))
            self.assertIn("datapulse-monthly.csv", response.getheader("Content-Disposition"))
            actual = list(csv.DictReader(response.read().decode().splitlines()))
            expected = [{k: "" if v is None else str(v) for k,v in row.items()}
                        for row in report(self.db, params)["monthly"]]
            self.assertEqual(actual, expected)
        finally:
            conn.close()
        self.assertEqual(self.request("/api/export?x=1")[0], 400)

    def test_research_snapshot_parity(self):
        from datapulse.reporting import snapshot
        status, data, _ = self.request("/api/research")
        self.assertEqual(status, 200)
        self.assertEqual(data, snapshot(self.db))
        self.assertEqual(self.request("/api/research?model=linear_trend")[0], 400)
        self.assertEqual(self.request("/api/research", method="POST")[0], 405)

    def test_research_downloads_exact_replay(self):
        from datapulse.reporting import bundle_bytes, verify_bundle
        expected = bundle_bytes(self.db)
        with tempfile.TemporaryDirectory() as target:
            for name in ("snapshot", "manifest"):
                conn = HTTPConnection("127.0.0.1", self.port, timeout=4)
                try:
                    conn.request("GET", "/api/research/" + name)
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.getheader("Content-Disposition"),
                                     f'attachment; filename="{name}.json"')
                    payload = response.read()
                    self.assertEqual(payload, expected[name + ".json"])
                    (Path(target) / (name + ".json")).write_bytes(payload)
                finally:
                    conn.close()
                self.assertEqual(self.request("/api/research/" + name + "?x=1")[0], 400)
            self.assertTrue(verify_bundle(self.db, target)["verified"])

    def test_bad_research_digest_fails_closed(self):
        from datapulse.reporting import bundle_bytes
        files = bundle_bytes(self.db)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        # Start the same explicit router with a damaged immutable snapshot.
        env = {**os.environ, "DP_DB": str(self.db), "DP_PORT": str(port),
               "DP_RESEARCH_SNAPSHOT": files["snapshot.json"].decode() + " ",
               "DP_RESEARCH_MANIFEST": files["manifest.json"].decode()}
        process = subprocess.Popen(
            [shutil.which("php"), "-S", f"127.0.0.1:{port}", "-t", "web/public", "web/router.php"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if process.poll() is not None:
                    self.fail("Tamper test router exited early")
                try:
                    conn = HTTPConnection("127.0.0.1", port, timeout=1)
                    conn.request("GET", "/api/research/snapshot")
                    response = conn.getresponse()
                    self.assertEqual(response.status, 503)
                    self.assertEqual(json.loads(response.read()), {"error":"Warehouse or analytics unavailable"})
                    conn.close()
                    break
                except OSError:
                    time.sleep(.05)
            else:
                self.fail("Tamper test router never started")
        finally:
            process.terminate()
            process.wait(timeout=10)
