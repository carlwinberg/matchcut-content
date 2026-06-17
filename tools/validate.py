#!/usr/bin/env python3
"""Validate authored Match Cut packs: JSON Schema + non-schema lint.

One gate, two passes over the same parsed pack (no second source of truth for
field names):

  * Schema (MCG-12/13): fields, closed type enum, additionalProperties, the
    explanation ship gate, and exactly-one-correct — Draft 2020-12 with the
    `date` format asserted, against schema/pack.schema.json.
  * Lint (MCG-14): the checks JSON Schema can't express — filename stem == id,
    unique question/option ids, and releaseDate <= opens <= closes.
  * Cross-pack lint: a film used as a correct answer must not be reused as an
    answer in another pack (the "spent films" no-reuse rule from the theme
    schedule). Keyed on the answer's TMDB entity id — the unambiguous single-film
    signal; non-film answers (people, novels, plays) carry no entity and are not
    spent. Always evaluated over the whole packs/ corpus, so it holds even when a
    single pack is passed on the command line.

Not yet wired here:
  - CI as a required, blocking check  -> MCG-15

Usage:
  python3 tools/validate.py [pack.yaml ...]      # defaults to packs/*.yaml
Exit code is non-zero if any pack fails (FAIL, never WARN).
"""
import datetime
import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from jsonschema.validators import validator_for

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "pack.schema.json"


class _NoDatesLoader(yaml.SafeLoader):
    """SafeLoader that keeps bare ISO dates as strings.

    Authors may write `releaseDate: 2026-06-05` unquoted, but a pack is canonically
    JSON (manifest.json, the SQLite pack) where dates are strings — and the schema
    types them as `format: date` strings. Dropping PyYAML's implicit timestamp
    resolver keeps the authored YAML natural while matching the canonical form.
    """


_NoDatesLoader.yaml_implicit_resolvers = {
    first_char: [(tag, regexp) for tag, regexp in mappings if tag != "tag:yaml.org,2002:timestamp"]
    for first_char, mappings in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text())
    cls = validator_for(schema)
    cls.check_schema(schema)
    # format_checker turns the "date" format into an assertion, not a hint.
    return cls(schema, format_checker=cls.FORMAT_CHECKER)


def load_pack(path: Path):
    return yaml.load(path.read_text(), Loader=_NoDatesLoader)


def schema_errors(validator: Draft202012Validator, data) -> list[str]:
    out = []
    for e in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = "/".join(str(p) for p in e.path) or "(root)"
        out.append(f"  {loc}: {e.message}")
    return out


def lint_pack(path: Path, data) -> list[str]:
    """Cross-field / cross-file checks the JSON Schema can't express (MCG-14).

    Runs on the same parsed data as the schema pass and is defensive against
    missing/ill-typed keys, so it can run even when the schema pass has already
    flagged structural problems (those are reported there, not duplicated here).
    """
    out: list[str] = []
    if not isinstance(data, dict):
        return out  # schema pass reports a non-object pack

    # filename stem == id
    pack_id = data.get("id")
    if isinstance(pack_id, str) and path.stem != pack_id:
        out.append(f"  (root): filename stem '{path.stem}' != pack id '{pack_id}'")

    # date order: releaseDate <= leaderboard.opens <= leaderboard.closes
    lb = data.get("leaderboard")
    lb = lb if isinstance(lb, dict) else {}
    seq = [
        ("releaseDate", data.get("releaseDate")),
        ("leaderboard/opens", lb.get("opens")),
        ("leaderboard/closes", lb.get("closes")),
    ]
    parsed = []
    for name, val in seq:
        if isinstance(val, str):
            try:
                parsed.append((name, datetime.date.fromisoformat(val)))
            except ValueError:
                pass  # malformed dates are the schema's format:date job
    for (n1, d1), (n2, d2) in zip(parsed, parsed[1:]):
        if d1 > d2:
            out.append(f"  (root): {n1} ({d1}) must be on or before {n2} ({d2})")

    # unique question ids in the pack; unique option ids within each question
    questions = data.get("questions")
    if isinstance(questions, list):
        seen_q: dict[str, int] = {}
        for i, q in enumerate(questions):
            if not isinstance(q, dict):
                continue
            qid = q.get("id")
            if isinstance(qid, str):
                if qid in seen_q:
                    out.append(
                        f"  questions/{i}: duplicate question id '{qid}' "
                        f"(first at questions/{seen_q[qid]})"
                    )
                else:
                    seen_q[qid] = i
            opts = q.get("options")
            if isinstance(opts, list):
                seen_o: dict[str, int] = {}
                for j, o in enumerate(opts):
                    if not isinstance(o, dict):
                        continue
                    oid = o.get("id")
                    if isinstance(oid, str):
                        if oid in seen_o:
                            out.append(
                                f"  questions/{i}/options/{j}: duplicate option id "
                                f"'{oid}' in question '{qid if isinstance(qid, str) else i}'"
                            )
                        else:
                            seen_o[oid] = j
    return out


def spent_answer_films(data):
    """Yield (tmdbId, title, year, qid) for each correct-answer film in a pack.

    A film is "spent" through its `entity` block — the TMDB anchor the schema
    only attaches to a correct answer that is a single titled work. Answers that
    are people, novels or plays carry no entity and are deliberately not spent.
    Defensive against missing/ill-typed keys so it can run alongside a failing
    schema pass.
    """
    if not isinstance(data, dict):
        return
    for q in data.get("questions") or []:
        if not isinstance(q, dict):
            continue
        entity = q.get("entity")
        if isinstance(entity, dict) and isinstance(entity.get("tmdbId"), int):
            yield entity["tmdbId"], entity.get("title"), entity.get("year"), q.get("id")


def reuse_errors(packs) -> list[str]:
    """Cross-pack lint: no answer film (by TMDB id) may be spent by two packs.

    `packs` is an iterable of (pack_id, parsed_data). Catches a film reused as a
    correct answer in a later pack, and also the same film answered twice within
    one pack. First spend wins; every later spend is reported against it.
    """
    seen: dict[int, tuple] = {}
    out: list[str] = []
    for pack_id, data in packs:
        for tmdb_id, title, year, qid in spent_answer_films(data):
            if tmdb_id in seen:
                p0, q0, t0, _ = seen[tmdb_id]
                out.append(
                    f"  {pack_id}/{qid}: answer film '{title}' ({year}, tmdbId "
                    f"{tmdb_id}) already spent by {p0}/{q0} ('{t0}')"
                )
            else:
                seen[tmdb_id] = (pack_id, qid, title, year)
    return out


def load_corpus(paths) -> list[tuple]:
    """[(pack_id, data)] for each parseable pack; skips YAML/non-object failures
    (those are reported by the per-file schema/lint pass)."""
    corpus = []
    for path in paths:
        try:
            data = load_pack(path)
        except yaml.YAMLError:
            continue
        if isinstance(data, dict):
            corpus.append((data.get("id") or path.stem, data))
    return corpus


def check_pack(validator: Draft202012Validator, path: Path) -> list[str]:
    try:
        data = load_pack(path)
    except yaml.YAMLError as e:
        return [f"  (root): YAML parse error: {e}"]
    return schema_errors(validator, data) + lint_pack(path, data)


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted((ROOT / "packs").glob("*.yaml"))
    if not paths:
        print("no packs to validate", file=sys.stderr)
        return 1
    validator = load_validator()
    failed = 0
    for path in paths:
        errs = check_pack(validator, path)
        if errs:
            failed += 1
            print(f"FAIL {path.name}")
            print("\n".join(errs))
        else:
            print(f"ok   {path.name}")

    # Cross-pack: always evaluated over the whole corpus, not just the files
    # passed in, so reuse is caught even when one pack is validated on its own.
    reuse = reuse_errors(load_corpus(sorted((ROOT / "packs").glob("*.yaml"))))
    if reuse:
        failed += 1
        print("FAIL (cross-pack: answer-film reuse)")
        print("\n".join(reuse))
    else:
        print("ok   (cross-pack: no answer-film reuse)")

    if failed:
        print(f"\n{failed} check(s) failed validation", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
