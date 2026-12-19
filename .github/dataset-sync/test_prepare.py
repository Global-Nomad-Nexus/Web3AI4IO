import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import prepare as p


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = b"cohort"
        self.item = dict(source_path="data/file.csv", dataset_path="metadata/file.csv",
                         bytes=len(self.data), sha256=hashlib.sha256(self.data).hexdigest())
        self.manifest = self.root / p.MANIFEST
        self.manifest.parent.mkdir(parents=True)
        self.write_manifest()

    def write_manifest(self):
        self.manifest.write_text(json.dumps(dict(release="v1", offchain_event_packs_included=False,
                                                 file_count=1, total_bytes=6, files=[self.item])))

    def test_missing_or_corrupt(self):
        run = p.Release(self.root, self.root / "staged")
        path = self.root / "test"
        path.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            run.include("metadata/file.csv", path, "test")
        self.assertFalse(run.origins)
        path.write_bytes(self.data)
        run.include("metadata/file.csv", path, "test")
        self.assertEqual((self.root / "staged/metadata/file.csv").read_bytes(), self.data)

    def test_scope(self):
        for name in ("metadata/../../test", "canonical/v1/token_metadata.csv", "other/input"):
            self.item["dataset_path"] = name
            self.write_manifest()
            with self.assertRaises(ValueError):
                p.read_manifest(self.root)

    def test_link(self):
        (self.root / "data").symlink_to(self.root)
        with self.assertRaises(ValueError):
            p.read_manifest(self.root)
