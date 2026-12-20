from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

from scripts.source_release import archive_bytes, build, verify


class SourceReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.repo / "README.md").write_text("Fictional demo\n")
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "capture.jpg").write_bytes(b"\xff\xd8\xff\xd9")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], stderr=subprocess.PIPE)

    def test_exact_commit_reproducibility_and_manifest(self):
        archive = self.root / "source.zip"
        result = build(self.repo, "HEAD", archive)
        first = archive.read_bytes()
        (self.repo / "README.md").write_text("uncommitted")
        (self.repo / "private.txt").write_text("untracked")
        self.assertEqual(first, archive_bytes(self.repo)[1])
        with zipfile.ZipFile(archive) as source:
            self.assertEqual(set(source.namelist()), {"README.md", "docs/capture.jpg", "SOURCE-MANIFEST.json"})
            manifest = json.loads(source.read("SOURCE-MANIFEST.json"))
            self.assertEqual(manifest["source_commit"], result["source_commit"])
            for row in manifest["files"]:
                data = source.read(row["path"])
                self.assertEqual(row["bytes"], len(data))
                self.assertEqual(row["sha256"], sha256(data).hexdigest())
        self.assertTrue(verify(self.repo, "HEAD", archive)["verified"])
        with self.assertRaises(FileExistsError):
            build(self.repo, "HEAD", archive)

    def test_modified_archive_and_other_revision_rejected(self):
        archive = self.root / "source.zip"
        build(self.repo, "HEAD", archive)
        original = archive.read_bytes()
        archive.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        with self.assertRaises(ValueError):
            verify(self.repo, "HEAD", archive)
        archive.write_bytes(original)
        (self.repo / "README.md").write_text("new commit")
        self.git("add", "README.md")
        self.git("commit", "-qm", "new")
        with self.assertRaises(ValueError):
            verify(self.repo, "HEAD", archive)
        self.assertTrue(verify(self.repo, "HEAD~1", archive)["verified"])

    def test_unexpected_path_and_symlink_rejected(self):
        (self.repo / "outside.txt").write_text("not part of allowed source")
        self.git("add", "outside.txt")
        self.git("commit", "-qm", "outside")
        with self.assertRaises(ValueError):
            archive_bytes(self.repo)
        self.git("rm", "outside.txt")
        (self.repo / "docs" / "link").symlink_to("../README.md")
        self.git("add", "docs/link")
        self.git("commit", "-qm", "link")
        with self.assertRaises(ValueError):
            archive_bytes(self.repo)
