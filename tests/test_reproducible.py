#!/usr/bin/env python3
"""Reproducible-build guard (MCG-29).

Building the same pack twice must produce byte-identical SQLite (same sha256), so
manifest checksums only change when content changes. Guards against accidental
non-determinism (unordered rows, embedded state). Byte-identity holds for a fixed
SQLite library version — see pack_format/README.md "Reproducibility".

Run:  python tests/test_reproducible.py     (also discoverable via `python -m unittest`)
"""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_packs import build_pack  # noqa: E402
from tools.validate import load_pack  # noqa: E402

GOLDEN = ROOT / "packs" / "noir_shadows_2026-w23.yaml"


class ReproducibleBuildTest(unittest.TestCase):
    def test_same_input_same_bytes(self):
        data = load_pack(GOLDEN)
        hashes = {
            hashlib.sha256(build_pack(data, Path(tempfile.mkdtemp())).read_bytes()).hexdigest()
            for _ in range(3)
        }
        self.assertEqual(len(hashes), 1, f"non-deterministic build: {hashes}")

    def test_canonical_page_size(self):
        import sqlite3
        out = build_pack(load_pack(GOLDEN), Path(tempfile.mkdtemp()))
        con = sqlite3.connect(out)
        try:
            self.assertEqual(con.execute("PRAGMA page_size").fetchone()[0], 4096)
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
