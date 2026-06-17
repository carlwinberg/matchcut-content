#!/usr/bin/env python3
"""Cross-pack 'spent films' no-reuse guard.

A film used as a correct answer is spent and may not be the answer to a question
in any other pack (the schedule's no-reuse rule). The signal is the answer's TMDB
`entity`. Proves the guard fires on a collision, stays quiet on distinct films and
on non-film (entity-less) answers, and that the *shipped* corpus is clean.

Run:  python tests/test_spent_films.py   (also discoverable via `python -m unittest`)
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # make `tools` importable however this is invoked

from tools.validate import load_corpus, reuse_errors, spent_answer_films  # noqa: E402

PACKS = sorted((ROOT / "packs").glob("*.yaml"))


def _pack(pack_id, *entities):
    """A minimal pack dict with one question per (tmdbId, title, year), plus a
    trailing entity-less question to prove non-film answers aren't spent."""
    questions = [
        {"id": f"q{i}", "entity": {"tmdbId": tid, "tmdbType": "movie", "title": t, "year": y}}
        for i, (tid, t, y) in enumerate(entities, start=1)
    ]
    questions.append({"id": "qx"})  # no entity -> not a spent film
    return pack_id, {"id": pack_id, "questions": questions}


class ReuseGuard(unittest.TestCase):
    def test_collision_is_reported_against_first_spender(self):
        a = _pack("pack_a", (238, "The Godfather", 1972))
        b = _pack("pack_b", (238, "The Godfather", 1972))
        errs = reuse_errors([a, b])
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("pack_b/q1", errs[0])
        self.assertIn("already spent by pack_a/q1", errs[0])
        self.assertIn("238", errs[0])

    def test_distinct_films_are_clean(self):
        a = _pack("pack_a", (238, "The Godfather", 1972))
        b = _pack("pack_b", (578, "Jaws", 1975))
        self.assertEqual(reuse_errors([a, b]), [])

    def test_entityless_answers_are_not_spent(self):
        # Two packs whose only questions lack an entity (people/novels/plays).
        a = ("pack_a", {"id": "pack_a", "questions": [{"id": "q1"}, {"id": "q2"}]})
        b = ("pack_b", {"id": "pack_b", "questions": [{"id": "q1"}]})
        self.assertEqual(list(spent_answer_films(a[1])), [])
        self.assertEqual(reuse_errors([a, b]), [])

    def test_same_film_twice_within_one_pack_is_caught(self):
        a = _pack("pack_a", (238, "The Godfather", 1972), (238, "The Godfather", 1972))
        self.assertEqual(len(reuse_errors([a])), 1)

    def test_shipped_corpus_has_no_reuse(self):
        self.assertEqual(reuse_errors(load_corpus(PACKS)), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
