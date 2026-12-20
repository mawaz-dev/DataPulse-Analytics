"""Generate an isolated fictional warehouse for a local-only container demo."""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from datapulse.dataset import export_dataset
from datapulse.database import import_dataset, audit_database
from scripts.serve import start_server


def prepare_demo(directory):
    root = Path(directory)
    dataset = root / "dataset"
    database = root / "retail.sqlite"
    export_dataset(dataset, seed=2026, rows=1200)
    import_dataset(dataset, database)
    audit_database(database)
    database.chmod(0o400)
    return database


def main():
    # The image is read-only; these files live exclusively in container tmpfs.
    directory = tempfile.mkdtemp(prefix="datapulse-", dir="/tmp")
    start_server(prepare_demo(directory), container=True)


if __name__ == "__main__":
    main()
