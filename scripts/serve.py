"""Audit the local fictional warehouse, then start the read-only PHP API."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from datapulse.reporting import bundle_bytes


def start_server(database, port=8766, *, container=False):
    """The container entrypoint binds inside its isolated network namespace."""
    if not 1024 <= port <= 65535:
        raise ValueError("Port must be in [1024,65535]")
    php = shutil.which("php")
    if not php:
        raise ValueError("Install 64-bit PHP 8.3+ with PDO_SQLite")
    subprocess.run([php, "-r", 'exit(PHP_INT_SIZE === 8 && PHP_VERSION_ID >= 80300 && extension_loaded("pdo_sqlite") ? 0 : 1);'], check=True)
    database = Path(database).resolve()
    # Generate the immutable research snapshot from the audited database at startup.
    # Only aggregate synthetic data crosses into PHP, not an arbitrary file path.
    bundle = bundle_bytes(database)
    payload = bundle["snapshot.json"]
    if len(payload) > 100_000:
        raise ValueError("Research snapshot exceeds the supported local size")
    env = {**os.environ, "DP_DB": str(database), "DP_PORT": str(port),
           "DP_RESEARCH_SNAPSHOT": payload.decode("utf-8"),
           "DP_RESEARCH_MANIFEST": bundle["manifest.json"].decode("utf-8")}
    print(f"Audited fictional warehouse — http://127.0.0.1:{port}", flush=True)
    # The normal CLI always binds loopback; only the isolated container binds all interfaces.
    bind = "0.0.0.0" if container else "127.0.0.1"
    os.execve(php, [php, "-S", f"{bind}:{port}", "-t", str(ROOT / "web/public"),
                    str(ROOT / "web/router.php")], env)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("database")
    p.add_argument("--port", type=int, default=8766)
    a = p.parse_args()
    try:
        start_server(a.database, a.port)
    except ValueError as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
