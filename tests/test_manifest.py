#!/usr/bin/env python3
"""Verify manifest.json generation + checksums (MCG-28).

Builds the worked example, writes a manifest, and checks the structure, that the
recorded sha256/size match the file, that verification passes clean, and that it
detects a tampered pack.

Run:  python tests/test_manifest.py     (also discoverable via `python -m unittest`)
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_packs import (  # noqa: E402
    MANIFEST_NAME, build_pack, manifest_entry, verify_manifest, write_manifest,
)
from tools.validate import load_pack  # noqa: E402

GOLDEN = ROOT / "packs" / "noir_shadows_2026-w23.yaml"


class ManifestTest(unittest.TestCase):
    def _build_dist(self):
        dist = Path(tempfile.mkdtemp())
        data = load_pack(GOLDEN)
        out = build_pack(data, dist)
        write_manifest(dist, [manifest_entry(data, out)])
        return dist, out

    def test_structure_and_checksum(self):
        dist, out = self._build_dist()
        manifest = json.loads((dist / MANIFEST_NAME).read_text())
        self.assertEqual(manifest["manifestVersion"], 1)
        self.assertEqual(len(manifest["packs"]), 1)
        e = manifest["packs"][0]
        for key in ("id", "packVersion", "schemaVersion", "releaseDate",
                    "leaderboard", "file", "size", "sha256"):
            self.assertIn(key, e)
        self.assertEqual(e["file"], out.name)
        self.assertEqual(e["size"], out.stat().st_size)
        self.assertEqual(e["sha256"], hashlib.sha256(out.read_bytes()).hexdigest())

    def test_verify_clean(self):
        dist, _ = self._build_dist()
        self.assertEqual(verify_manifest(dist), [])

    def test_verify_detects_tampering(self):
        dist, out = self._build_dist()
        with out.open("ab") as f:
            f.write(b"corrupt")  # change the pack after the manifest was written
        problems = verify_manifest(dist)
        self.assertTrue(problems, "tampering should be detected")
        self.assertTrue(any("sha256" in p or "size" in p for p in problems))


if __name__ == "__main__":
    unittest.main(verbosity=2)
