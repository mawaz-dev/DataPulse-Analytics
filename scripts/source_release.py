"""Build and verify an audited deterministic ZIP from an exact Git commit."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "SOURCE-MANIFEST.json"
ROOT_FILES = frozenset({".gitignore", ".dockerignore", "Dockerfile", "README.md",
                        "requirements-media.txt"})
ROOT_DIRS = frozenset({".github", "data", "datapulse", "docs", "scripts", "sql", "tests", "web"})
MAX_FILE_BYTES = 10_000_000
MAX_TOTAL_BYTES = 50_000_000


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def validate_path(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or str(path) != name
            or "\\" in name or any(part in ("..", ".") for part in path.parts)
            or any(ord(char) < 32 for char in name)
            or not (name in ROOT_FILES or (len(path.parts) > 1 and path.parts[0] in ROOT_DIRS))):
        raise ValueError(f"Unexpected source path: {name!r}")
    if any(part in (".git", "__pycache__", "artifacts", ".env", ".venv") for part in path.parts):
        raise ValueError(f"Generated or private path not allowed: {name!r}")


def committed_files(root, revision):
    commit = git(root, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode().strip()
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", commit):
        raise ValueError("Unexpected Git object ID")
    listing = git(root, "ls-tree", "-r", "-l", "-z", commit)
    files = {}
    total = 0
    for row in listing.split(b"\0"):
        if not row:
            continue
        meta, raw_path = row.split(b"\t", 1)
        mode, kind, object_id, size = meta.decode("ascii").split()
        name = raw_path.decode("utf-8", errors="strict")
        validate_path(name)
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"Not a regular committed source file: {name}")
        count = int(size)
        total += count
        if count > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES or name in files:
            raise ValueError("Source archive exceeds limits or contains duplicate paths")
        content = git(root, "cat-file", "blob", object_id)
        if len(content) != count:
            raise ValueError("Git blob length mismatch")
        files[name] = (mode, content)
    if "README.md" not in files:
        raise ValueError("README.md required")
    return commit, files


def archive_bytes(root, revision="HEAD"):
    commit, files = committed_files(root, revision)
    manifest = {
        "schema_version": 1,
        "source_commit": commit,
        "files": [
            {"path": path, "mode": mode, "bytes": len(content),
             "sha256": sha256(content).hexdigest()}
            for path, (mode, content) in sorted(files.items())
        ],
    }
    metadata = (json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")
    entries = {**files, MANIFEST: ("100644", metadata)}
    stream = io.BytesIO()
    # Stored ZIP entries and fixed metadata avoid compressor/version/date drift.
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED) as archive:
        for path, (mode, content) in sorted(entries.items()):
            info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = int(mode, 8) << 16
            archive.writestr(info, content)
    return commit, stream.getvalue()


def build(root, revision, destination):
    commit, content = archive_bytes(root, revision)
    with Path(destination).open("xb") as stream:
        stream.write(content)
    return {"source_commit": commit, "bytes": len(content), "sha256": sha256(content).hexdigest()}


def verify(root, revision, archive):
    """Replay trusted committed bytes; never extract or trust the embedded manifest."""
    commit, expected = archive_bytes(root, revision)
    path = Path(archive)
    if path.is_symlink() or not path.is_file() or path.stat().st_size != len(expected):
        raise ValueError("Archive size/type mismatch")
    if path.read_bytes() != expected:
        raise ValueError("Archive differs from canonical committed source")
    return {"verified": True, "source_commit": commit, "bytes": len(expected),
            "sha256": sha256(expected).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("build", "verify"))
    parser.add_argument("archive")
    parser.add_argument("--ref", default="HEAD", help="Trusted Git commit or ref")
    args = parser.parse_args()
    try:
        operation = build if args.operation == "build" else verify
        result = operation(ROOT, args.ref, args.archive)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
