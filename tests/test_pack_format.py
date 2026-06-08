#!/usr/bin/env python3
"""Verify the prebuilt-pack SQLite format (MCG-26).

Applies pack_format/schema.sql to a fresh SQLite database and checks: the DDL is
valid, the format version is set, the documented tables/columns exist, and a minimal
pack round-trips (incl. reading the answer key the way the re-scorer will).

Run:  python tests/test_pack_format.py     (also discoverable via `python -m unittest`)
"""
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL = (ROOT / "pack_format" / "schema.sql").read_text()

PACK_FORMAT_VERSION = 1


class PackFormatTest(unittest.TestCase):
    def _db(self) -> sqlite3.Connection:
        con = sqlite3.connect(":memory:")
        con.executescript(SCHEMA_SQL)
        return con

    def test_ddl_applies_and_sets_format_version(self):
        con = self._db()
        version = con.execute("PRAGMA user_version").fetchone()[0]
        self.assertEqual(version, PACK_FORMAT_VERSION)

    def test_tables_and_key_columns(self):
        con = self._db()
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertLessEqual({"pack", "question", "option"}, tables)

        pack_cols = {r[1] for r in con.execute("PRAGMA table_info(pack)")}
        self.assertLessEqual(
            {"id", "title", "theme", "schema_version", "pack_version",
             "release_date", "leaderboard_opens", "leaderboard_closes"}, pack_cols)

        q_cols = {r[1] for r in con.execute("PRAGMA table_info(question)")}
        self.assertLessEqual(
            {"id", "ordinal", "type", "difficulty", "prompt", "explanation",
             "source", "entity_tmdb_id", "entity_tmdb_type", "entity_title",
             "entity_year"}, q_cols)

        o_cols = {r[1] for r in con.execute("PRAGMA table_info(option)")}
        self.assertLessEqual({"question_id", "id", "ordinal", "text", "is_correct"}, o_cols)

    def test_minimal_pack_round_trips_with_answer_key(self):
        con = self._db()
        con.execute(
            "INSERT INTO pack VALUES (?,?,?,?,?,?,?,?)",
            ("noir_shadows_2026-w23", "Shadows & Venetian Blinds", "film-noir",
             "1.0.0", 1, "2026-06-05", "2026-06-05", "2026-06-12"))
        con.execute(
            "INSERT INTO question (id,ordinal,type,difficulty,prompt,explanation,source) "
            "VALUES (?,?,?,?,?,?,?)",
            ("q1", 1, "scene", 1, "A prompt?", "Because.", "Test source"))
        con.execute("INSERT INTO option VALUES (?,?,?,?,?)", ("q1", "a", 1, "Sunset Boulevard", 1))
        con.execute("INSERT INTO option VALUES (?,?,?,?,?)", ("q1", "b", 2, "Double Indemnity", 0))
        con.commit()

        # The re-scorer (MCG-11) reads the key straight from the file.
        correct = con.execute(
            "SELECT id FROM option WHERE question_id='q1' AND is_correct=1").fetchall()
        self.assertEqual(correct, [("a",)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
