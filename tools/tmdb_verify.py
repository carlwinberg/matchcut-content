#!/usr/bin/env python3
"""MCG-49: fact-check authored `entity` blocks against TMDB.

Fact-check / enrichment ONLY — it confirms canonical title/year for an entity's
tmdbId/tmdbType and reports discrepancies. It never rewrites packs and never gates
the build.

With no TMDB credential it now exits 1 rather than 0 (WBG-86). It was previously
"offline-safe", returning 0 so it could run anywhere — but that made a check which
verified NOTHING indistinguishable from one that passed. It is invoked deliberately
by an author, and it is not in CI (validate.yml runs validate.py), so failing loudly
costs nothing and silence cost correctness.
The URL-building / parsing / comparison logic is pure and unit-tested.

Credential (MCG-80): prefer TMDB_READ_ACCESS_TOKEN (a TMDB v4 token) — sent as an
`Authorization: Bearer` header so it never travels in the URL (where it would leak
into proxy / access logs). Falls back to a legacy v3 TMDB_API_KEY in the query
string if only that is set.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TMDB_BASE = "https://api.themoviedb.org/3"


def tmdb_endpoint(tmdb_id: int, tmdb_type: str) -> str:
    """Resource URL with NO credential in it (used with the Bearer-header path)."""
    return f"{TMDB_BASE}/{tmdb_type}/{tmdb_id}"


def tmdb_url(tmdb_id: int, tmdb_type: str, api_key: str) -> str:
    """Legacy v3 URL with the key in the query string (fallback path)."""
    return f"{tmdb_endpoint(tmdb_id, tmdb_type)}?api_key={api_key}"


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


def _bearer_fetch(token: str):
    """Fetch with the credential in an Authorization header (TMDB v4) — never in the URL."""
    def fetch(tmdb_id, tmdb_type):
        req = urllib.request.Request(
            tmdb_endpoint(tmdb_id, tmdb_type),
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.load(resp)
    return fetch


def _api_key_fetch(api_key: str):
    """Legacy fallback: credential in the query string (TMDB v3)."""
    def fetch(tmdb_id, tmdb_type):
        with urllib.request.urlopen(tmdb_url(tmdb_id, tmdb_type, api_key), timeout=10) as resp:
            return json.load(resp)
    return fetch


def looks_like_v4_token(value: str) -> bool:
    """A TMDB v4 read token is a JWT; a v3 key is 32 hex characters."""
    return value.startswith("eyJ") or len(value) > 64


def main() -> int:
    token = os.environ.get("TMDB_READ_ACCESS_TOKEN")
    api_key = os.environ.get("TMDB_API_KEY")

    # Guard the WBG-86 trap: TMDB_API_KEY is sent as a ?api_key= QUERY PARAMETER.
    # A v4 token put there would travel in the URL and land in access logs,
    # proxy logs and shell history. Refuse rather than leak it.
    if api_key and looks_like_v4_token(api_key):
        print(
            "tmdb_verify: TMDB_API_KEY looks like a v4 read token, but that "
            "variable is sent as a URL query parameter — which would leak the "
            "credential into logs. Set TMDB_READ_ACCESS_TOKEN instead.",
            file=sys.stderr,
        )
        return 2

    if token:
        fetch = _bearer_fetch(token)
    elif api_key:
        print(
            "tmdb_verify: using legacy TMDB_API_KEY (query param) — set "
            "TMDB_READ_ACCESS_TOKEN (a v4 token) to send the credential as a header instead."
        )
        fetch = _api_key_fetch(api_key)
    else:
        # Exit non-zero: this is a fact-check invoked deliberately, so "no
        # credential" means it verified nothing. Returning 0 made a skipped
        # check indistinguishable from a passed one (WBG-86). Not run in CI —
        # .github/workflows/validate.yml runs validate.py, not this.
        print(
            "tmdb_verify: no TMDB credential set — nothing was verified. "
            "Set TMDB_READ_ACCESS_TOKEN (v4, sent as a header).",
            file=sys.stderr,
        )
        return 1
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
