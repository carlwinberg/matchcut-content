"""MCG-49: pure logic of the TMDB fact-check helper."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tools.tmdb_verify import (  # noqa: E402
    discrepancies,
    parse_tmdb,
    tmdb_endpoint,
    tmdb_url,
    verify_pack,
)


class TestTmdbVerify(unittest.TestCase):
    def test_url(self):
        self.assertEqual(
            tmdb_url(599, "movie", "KEY"),
            "https://api.themoviedb.org/3/movie/599?api_key=KEY",
        )

    def test_endpoint_carries_no_credential(self):
        # The Bearer-header path uses this URL — the credential must NOT be in it.
        url = tmdb_endpoint(599, "movie")
        self.assertEqual(url, "https://api.themoviedb.org/3/movie/599")
        self.assertNotIn("api_key", url)

    def test_parse_movie_and_tv(self):
        self.assertEqual(parse_tmdb("movie", {"title": "Sunset Boulevard", "release_date": "1950-08-10"}),
                         ("Sunset Boulevard", 1950))
        self.assertEqual(parse_tmdb("tv", {"name": "Twin Peaks", "first_air_date": "1990-04-08"}),
                         ("Twin Peaks", 1990))

    def test_discrepancies(self):
        entity = {"tmdbId": 599, "tmdbType": "movie", "title": "Sunset Boulevard", "year": 1950}
        self.assertEqual(discrepancies(entity, "Sunset Boulevard", 1950), [])  # match
        self.assertTrue(any("title" in d for d in discrepancies(entity, "Ace in the Hole", 1950)))
        self.assertTrue(any("year" in d for d in discrepancies(entity, "Sunset Boulevard", 1951)))
        self.assertTrue(discrepancies(entity, None, None))  # no TMDB record

    def test_verify_pack_uses_injected_fetch(self):
        pack = {
            "questions": [
                {"id": "q1", "entity": {"tmdbId": 599, "tmdbType": "movie", "title": "Sunset Blvd", "year": 1950}},
                {"id": "q2"},  # no entity -> skipped
            ]
        }
        fixture = {599: {"title": "Sunset Boulevard", "release_date": "1950-08-10"}}
        results = verify_pack(pack, lambda tid, ttype: fixture[tid])
        self.assertEqual(len(results), 1)
        qid, issues = results[0]
        self.assertEqual(qid, "q1")
        self.assertTrue(any("title" in i for i in issues))  # 'Sunset Blvd' != 'Sunset Boulevard'


if __name__ == "__main__":
    unittest.main()
