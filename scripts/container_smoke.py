"""Reconcile the running demo container with independent local Python calculations."""
import json
from pathlib import Path
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datapulse.analytics import report
from datapulse.reporting import verify_bundle
from scripts.container_start import prepare_demo

BASE = "http://127.0.0.1:8766"


def get(path, **kwargs):
    with urlopen(Request(BASE + path, **kwargs), timeout=3) as response:
        return response.read()


def await_health(attempts=60):
    for attempt in range(attempts):
        try:
            health = json.loads(get("/api/health"))
        except (URLError, TimeoutError, ConnectionError):
            if attempt + 1 < attempts:
                time.sleep(1)
        else:
            return health
    raise RuntimeError("Container did not become ready")


def main():
    health = await_health()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = prepare_demo(root)
        expected = report(db)
        if health.get("source_sha256") != expected["source_sha256"]:
            raise RuntimeError("Container source mismatch")
        if json.loads(get("/api/report")) != expected:
            raise RuntimeError("Container report mismatch")
        bundle = root / "bundle"
        bundle.mkdir()
        for name in ("snapshot", "manifest"):
            (bundle / (name + ".json")).write_bytes(get("/api/research/" + name))
        verify_bundle(db, bundle)
        if b"DataPulse" not in get("/"):
            raise RuntimeError("Dashboard missing")
        for options, status in [(dict(headers={"Host": "external.example"}), 403),
                                (dict(method="POST"), 405)]:
            try:
                get("/api/health", **options)
            except HTTPError as error:
                if error.code != status:
                    raise
            else:
                raise RuntimeError("Unsafe request was accepted")
    print("Container HTTP parity, bundle replay and rejection checks passed.")


if __name__ == "__main__":
    main()
