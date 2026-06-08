#!/usr/bin/env python3
"""Validate authored Match Cut packs against the canonical JSON Schema.

MCG-12 scope: structural validation (fields, closed type enum, additionalProperties,
required-ness incl. the explanation ship gate) against schema/pack.schema.json,
using Draft 2020-12 with format assertions (date) turned on.

Not yet covered here (later stories):
  - exactly-one-correct-option enforcement       -> MCG-13
  - filename stem == id, unique ids, date order  -> MCG-14 (lint)
  - CI wiring as a required, blocking check       -> MCG-15

Usage:
  python3 tools/validate.py [pack.yaml ...]      # defaults to packs/*.yaml
Exit code is non-zero if any pack fails (FAIL, never WARN).
"""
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


def validate_pack(validator: Draft202012Validator, path: Path) -> list[str]:
    data = yaml.load(path.read_text(), Loader=_NoDatesLoader)
    errors = sorted(validator.iter_errors(data), key=lambda e: list(e.path))
    out = []
    for e in errors:
        loc = "/".join(str(p) for p in e.path) or "(root)"
        out.append(f"  {loc}: {e.message}")
    return out


def main(argv: list[str]) -> int:
    paths = [Path(a) for a in argv] or sorted((ROOT / "packs").glob("*.yaml"))
    if not paths:
        print("no packs to validate", file=sys.stderr)
        return 1
    validator = load_validator()
    failed = 0
    for path in paths:
        errs = validate_pack(validator, path)
        if errs:
            failed += 1
            print(f"FAIL {path.name}")
            print("\n".join(errs))
        else:
            print(f"ok   {path.name}")
    if failed:
        print(f"\n{failed} pack(s) failed validation", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
