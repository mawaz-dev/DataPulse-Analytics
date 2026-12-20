"""Pin actual reviewed research capture bytes to their provenance."""
from hashlib import sha256
from pathlib import Path
import unittest


class ResearchMediaTests(unittest.TestCase):
    def test_reviewed_capture_integrity(self):
        media = Path(__file__).resolve().parents[1] / "docs/media"
        checksums = {
            "research.jpg": "609a22bb90a5f3d1be1de3b625d5133ceffaad4b4d76103df81f563e9bbc926c",
            "research-anomalies.jpg": "240bd10caf1ada43b78d50b55c55798df15ec08b6aec959b44141a9a2258e63c",
            "research-mobile.jpg": "7d364af1401129a18c517bd00fa5d4817dae031ab4b3f14674b8f5ee4739d607",
            "research-walkthrough.mp4": "17548cb57de504c63b811ce1e101b661acc20a0ded9787eda0af6db3a33eb6bb",
        }
        for name, digest in checksums.items():
            with self.subTest(name=name):
                data = (media / name).read_bytes()
                self.assertEqual(sha256(data).hexdigest(), digest)
                if name.endswith(".jpg"):
                    self.assertTrue(data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"))
                else:
                    self.assertEqual(data[4:8], b"ftyp")
