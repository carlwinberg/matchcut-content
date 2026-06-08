#!/usr/bin/env python3
"""MCG-49: fact-check authored `entity` blocks against TMDB.

Fact-check / enrichment ONLY — it confirms canonical title/year for an entity's
tmdbId/tmdbType and reports discrepancies. It never rewrites packs and never gates
the build. Offline-safe: with no TMDB_API_KEY it skips the live call and exits 0.
The URL-building / parsing / comparison logic is pure and unit-tested.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TMDB_BASE = "https://api.themoviedb.org/3"


def tmdb_url(tmdb_id: int, tmdb_type: str, api_key: str) -> str:
    return f"{TMDB_BASE}/{tmdb_type}/{tmdb_id}?api_key={api_key}"


def _year(date_str):
    if date_str and len(date_str) >= 4 and date_str[:4].isdigit():
        return int(date_str[:4])
    return None


def parse_tmdb(tmdb_type: str, payload: dict):
    """(canonical_title, canonical_year) from a TMDB record; year may be None."""
    if tmdb_type == "movie":
        return payload.get("title"), _year(payload.get("release_date"))
    if tmdb_type == "tv":
        return payload.get("name"), _year(payload.get("first_air_date"))
    return None, None


def discrepancies(entity: dict, canonical_title, canonical_year) -> list:
    """Human-readable mismatches between an authored entity and TMDB (empty == OK)."""
    if canonical_title is None:
        return [f"TMDB returned no title for {entity['tmdbType']} {entity['tmdbId']}"]
    issues = []
    if entity["title"].strip().lower() != canonical_title.strip().lower():
        issues.append(f"title: authored '{entity['title']}' != TMDB '{canonical_title}'")
    if canonical_year is not None and int(entity["year"]) != canonical_year:
        issues.append(f"year: authored {entity['year']} != TMDB {canonical_year}")
    return issues


def pack_entities(pack: dict):
    for q in pack.get("questions", []):
        entity = q.get("entity")
        if entity:
            yield q.get("id"), entity


def verify_pack(pack: dict, fetch) -> list:
    """fetch(tmdb_id, tmdb_type) -> TMDB payload. Returns [(qid, [issues])] for entities with issues."""
    results = []
    for qid, entity in pack_entities(pack):
        payload = fetch(entity["tmdbId"], entity["tmdbType"])
        title, year = parse_tmdb(entity["tmdbType"], payload)
        issues = discrepancies(entity, title, year)
        if issues:
            results.append((qid, issues))
    return results


def _live_fetch(api_key: str):
    def fetch(tmdb_id, tmdb_type):
        with urllib.request.urlopen(tmdb_url(tmdb_id, tmdb_type, api_key), timeout=10) as resp:
            return json.load(resp)
    return fetch


def main() -> int:
    api_key = os.environ.get("TMDB_API_KEY")
    if not api_key:
        print("tmdb_verify: no TMDB_API_KEY set — skipping live fact-check (set it to verify).")
        return 0
    fetch = _live_fetch(api_key)
    any_issues = False
    for path in sorted((ROOT / "packs").glob("*.yaml")):
        pack = yaml.safe_load(path.read_text())
        results = verify_pack(pack, fetch)
        if results:
            any_issues = True
            print(f"{path.name}:")
            for qid, issues in results:
                for issue in issues:
                    print(f"  [{qid}] {issue}")
        else:
            print(f"{path.name}: entities OK")
    # Report-only: a non-zero code flags discrepancies for the author, but this is
    # NOT wired into the CI build gate (fact-check, not load-bearing).
    return 1 if any_issues else 0


if __name__ == "__main__":
    sys.exit(main())
