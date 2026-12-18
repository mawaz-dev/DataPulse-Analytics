"""Audit the local fictional warehouse, then start the read-only PHP API."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from datapulse.database import audit_database


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database")
    p.add_argument("--port", type=int, default=8766)
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("Port must be in [1024,65535]")
    php = shutil.which("php")
    if not php:
        p.error("Install 64-bit PHP 8.3+ with PDO_SQLite")
    subprocess.run([php, "-r", 'exit(PHP_INT_SIZE === 8 && PHP_VERSION_ID >= 80300 && extension_loaded("pdo_sqlite") ? 0 : 1);'], check=True)
    database = Path(a.database).resolve()
    audit_database(database)
    env = {**os.environ, "DP_DB": str(database), "DP_PORT": str(a.port)}
    print(f"Audited fictional warehouse — http://127.0.0.1:{a.port}", flush=True)
    # The explicit router controls every path. No public bind or user-supplied database path.
    os.execve(php, [php, "-S", f"127.0.0.1:{a.port}", "-t", str(ROOT / "web/public"),
                    str(ROOT / "web/router.php")], env)


if __name__ == "__main__":
    main()
