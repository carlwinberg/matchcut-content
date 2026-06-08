#!/usr/bin/env python3
"""Verify the YAML -> SQLite pack builder (MCG-27).

Builds the worked-example pack into a temp SQLite and checks the format version,
row counts, and that the answer key matches the YAML.

Run:  python tests/test_build_packs.py     (also discoverable via `python -m unittest`)
"""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.build_packs import DEFAULT_PACK_VERSION, build_pack  # noqa: E402
from tools.validate import load_pack  # noqa: E402

GOLDEN = ROOT / "packs" / "noir_shadows_2026-w23.yaml"


class BuildPacksTest(unittest.TestCase):
    def _build(self):
        data = load_pack(GOLDEN)
        out = build_pack(data, Path(tempfile.mkdtemp()))
        return out, data

    def test_filename_is_id_and_version(self):
        out, data = self._build()
        self.assertEqual(out.name, f"{data['id']}-{DEFAULT_PACK_VERSION}.sqlite")

    def test_format_version_and_pack_row(self):
        out, data = self._build()
        con = sqlite3.connect(out)
        try:
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 1)
            row = con.execute(
                "SELECT id, schema_version, pack_version FROM pack").fetchone()
            self.assertEqual(row, (data["id"], data["schemaVersion"], DEFAULT_PACK_VERSION))
        finally:
            con.close()

    def test_rows_and_answer_key_match_yaml(self):
        out, data = self._build()
        con = sqlite3.connect(out)
        try:
            n_q = con.execute("SELECT count(*) FROM question").fetchone()[0]
            self.assertEqual(n_q, len(data["questions"]))

            for q in data["questions"]:
                yaml_correct = next(o["id"] for o in q["options"] if o.get("correct"))
                db_correct = con.execute(
                    "SELECT id FROM option WHERE question_id=? AND is_correct=1",
                    (q["id"],)).fetchall()
                self.assertEqual(db_correct, [(yaml_correct,)],
                                 f"{q['id']}: answer key mismatch")
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
