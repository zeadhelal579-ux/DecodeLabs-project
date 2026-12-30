"""The packaged captures must still resolve after moving the repository."""
import json
from pathlib import Path
import unittest

class ManifestTest(unittest.TestCase):
    def test_portable_recordings(self):
        runs = Path(__file__).resolve().parents[1] / "runs"
        manifest = runs / "gearbox-showcase/manifest.json"
        rows = json.loads(manifest.read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 6)
        for row in rows:
            for field in ("audio", "encoder"):
                relative = Path(row[field])
                self.assertFalse(relative.is_absolute())
                target = (manifest.parent / relative).resolve()
                self.assertTrue(target.is_relative_to(runs))
                self.assertGreater(target.stat().st_size, 0)

if __name__ == "__main__":
    unittest.main()
